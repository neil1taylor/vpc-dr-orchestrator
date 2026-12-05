# Configure standby and continuous replication for DR tiers

Provision standby infrastructure, set up continuous replication, and register DR agents for the Critical and Always On tiers in the DR Orchestrator.

By the end of this tutorial you will have:

- Standby infrastructure provisioned, synced and checked
- Continuous replication set up and started
- DR agents registered

![Set up standby and continuous replication: Standby infrastructure is provisioned and synced; Continuous replication is started; A DR agent is registered.](images/10-advanced-protection.drawio.svg)

[Download the diagram](images/10-advanced-protection.drawio.svg) to open and edit it in draw.io. Grey labels are context that already exists; bold labels are what this tutorial sets up or runs.

1. Standby infrastructure is provisioned and synced.
2. Continuous replication is started.
3. A DR agent is registered.

## Before you begin

- [Create DR applications and assign VPC resources to them](03-applications-and-resources.md) completed (applications exist)
- Shell variables: `BASE_URL`, `ACCOUNT_ID`, `APP_ID`

## Terms used in this tutorial

- **Standby infrastructure**: Resources in the target region that are pre-built, stopped or running, depending on the tier.
- **Continuous replication**: Ongoing copying of data to the target region instead of copying at intervals.
- **DR agent**: A VSI that the Critical and Always On tiers require.

## Variable Recap

```bash
export BASE_URL=http://localhost:8080
export ACCOUNT_ID=$(curl -s $BASE_URL/api/v1/settings/accounts | jq -r '.[0].id')
export APP_ID=$(curl -s $BASE_URL/api/v1/applications | jq -r '.items[] | select(.name == "E-Commerce Platform") | .id')
```

## Understanding Advanced Tiers

| Tier | Standby Infrastructure | Continuous Replication | DR Agents |
|------|------------------------|----------------------|-----------|
| Essential | No | No | No |
| Business | VPC networking only | No | No |
| Critical | Full stack (stopped) | Optional | Required |
| Always On | Full stack (running) | Required | Required |

---

## Standby Infrastructure Management

Standby infrastructure is pre-provisioned compute and storage in the target region, ready for rapid failover. For **Critical** tier, instances are stopped (pay only for storage). For **Always On**, instances are running.

### Step 1: Provision Standby

Ensure the application is at the critical tier:

```bash
# Upgrade to critical if needed
curl -s -X PATCH $BASE_URL/api/v1/applications/$APP_ID \
  -H "Content-Type: application/json" \
  -d '{"tier": "critical"}' | jq '{name, tier}'
```

Provision standby infrastructure in the target region:

```bash
curl -s -X POST $BASE_URL/api/v1/applications/$APP_ID/standby/provision | jq
```

Expected response:

```json
{
  "status": "provisioning",
  "message": "Standby infrastructure provisioning initiated in us-east",
  "resources": [
    { "type": "vsi", "name": "web-server-1-standby", "status": "provisioning" },
    { "type": "vsi", "name": "app-server-1-standby", "status": "provisioning" },
    { "type": "volume", "name": "web-server-1-boot-standby", "status": "provisioning" }
  ]
}
```

### Step 2: Check Standby Status

```bash
curl -s $BASE_URL/api/v1/applications/$APP_ID/standby | jq
```

Expected response:

```json
{
  "status": "provisioned",
  "target_region": "us-east",
  "resources": [
    { "type": "vsi", "name": "web-server-1-standby", "status": "stopped" },
    { "type": "vsi", "name": "app-server-1-standby", "status": "stopped" },
    { "type": "volume", "name": "web-server-1-boot-standby", "status": "available" }
  ],
  "last_sync_at": null
}
```

For critical tier, standby VSIs are in `stopped` state.

### Step 3: Sync Standby

Synchronize data to standby volumes from the latest snapshots:

```bash
curl -s -X POST $BASE_URL/api/v1/applications/$APP_ID/standby/sync | jq
```

Expected response:

```json
{
  "status": "syncing",
  "message": "Synchronizing standby volumes from latest snapshots",
  "sync_started_at": "2026-02-26T12:30:00Z"
}
```

### Step 4: Activate Standby

Start the standby instances (transitions from stopped to running):

```bash
curl -s -X POST $BASE_URL/api/v1/applications/$APP_ID/standby/activate | jq
```

Expected response:

```json
{
  "status": "active",
  "message": "Standby infrastructure activated. All instances running in us-east."
}
```

### Step 5: Decommission Standby

Remove all standby resources:

```bash
curl -s -X DELETE $BASE_URL/api/v1/applications/$APP_ID/standby | jq
```

Expected response:

```json
{
  "status": "decommissioning",
  "message": "Standby infrastructure decommission initiated"
}
```

---

## Continuous Replication

Continuous replication provides near-zero RPO by streaming changes in real-time, rather than relying on periodic snapshots. This is required for the **Always On** tier.

### Step 6: Set Up Continuous Replication

First, upgrade the application to always_on tier:

```bash
export PAYMENT_APP_ID=$(curl -s $BASE_URL/api/v1/applications | jq -r '.items[] | select(.name == "Payment Gateway") | .id')

curl -s -X PATCH $BASE_URL/api/v1/applications/$PAYMENT_APP_ID \
  -H "Content-Type: application/json" \
  -d '{"tier": "always_on"}' | jq '{name, tier}'
```

Set up a database streaming replication:

```bash
curl -s -X POST $BASE_URL/api/v1/applications/$PAYMENT_APP_ID/continuous-replication \
  -H "Content-Type: application/json" \
  -d '{
    "replication_type": "db_streaming",
    "source_config": "{\"host\": \"db-primary.us-south\", \"port\": 5432, \"database\": \"payments\"}",
    "target_config": "{\"host\": \"db-replica.us-east\", \"port\": 5432, \"database\": \"payments\"}"
  }' | jq
```

Expected response:

```json
{
  "id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  "application_id": "...",
  "replication_type": "db_streaming",
  "source_config": "{\"host\": \"db-primary.us-south\", \"port\": 5432, \"database\": \"payments\"}",
  "target_config": "{\"host\": \"db-replica.us-east\", \"port\": 5432, \"database\": \"payments\"}",
  "status": "configured",
  "lag_seconds": null,
  "lag_bytes": null,
  "agent_id": null,
  "created_at": "2026-02-26T12:45:00Z",
  "updated_at": "2026-02-26T12:45:00Z"
}
```

Save the replication ID:

```bash
export REPL_ID=$(curl -s -X POST $BASE_URL/api/v1/applications/$PAYMENT_APP_ID/continuous-replication \
  -H "Content-Type: application/json" \
  -d '{
    "replication_type": "db_streaming",
    "source_config": "{\"host\": \"db-primary.us-south\", \"port\": 5432, \"database\": \"payments\"}",
    "target_config": "{\"host\": \"db-replica.us-east\", \"port\": 5432, \"database\": \"payments\"}"
  }' | jq -r '.id')
echo "REPL_ID=$REPL_ID"
```

Replication types: `db_streaming`, `file_sync`, `block_mirror`.

### Step 7: Start Replication

```bash
curl -s -X POST $BASE_URL/api/v1/applications/$PAYMENT_APP_ID/continuous-replication/$REPL_ID/start | jq '{status, lag_seconds}'
```

Expected response:

```json
{
  "status": "active",
  "lag_seconds": 0.5
}
```

### Step 8: Check Replication Lag

```bash
curl -s $BASE_URL/api/v1/applications/$PAYMENT_APP_ID/continuous-replication/$REPL_ID/lag | jq
```

Expected response:

```json
{
  "replication_id": "...",
  "status": "active",
  "replication_type": "db_streaming",
  "lag_seconds": 0.3,
  "lag_bytes": 1024,
  "updated_at": "2026-02-26T12:50:00Z"
}
```

A `lag_seconds` close to 0 means near-zero RPO.

### Step 9: List All Continuous Replications

```bash
curl -s $BASE_URL/api/v1/applications/$PAYMENT_APP_ID/continuous-replication | jq '.items[] | {replication_type, status, lag_seconds}'
```

### Step 10: Stop Replication

```bash
curl -s -X POST $BASE_URL/api/v1/applications/$PAYMENT_APP_ID/continuous-replication/$REPL_ID/stop | jq '{status}'
```

Expected response:

```json
{
  "status": "stopped"
}
```

---

## DR Agents

DR Agents are lightweight VSIs (2 vCPU, 4 GB RAM) deployed in source and target VPCs. They handle advanced operations like continuous replication monitoring, application-level health checks, and coordinated failover commands. Required for Critical and Always On tiers.

### Step 11: Register an Agent

```bash
curl -s -X POST $BASE_URL/api/v1/agents/register \
  -H "Content-Type: application/json" \
  -d '{
    "vsi_id": "agent-vsi-us-south-001",
    "region": "us-south",
    "account_id": "'$ACCOUNT_ID'",
    "capabilities": ["replication_monitor", "health_check", "failover_coordinator"]
  }' | jq
```

Expected response:

```json
{
  "id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  "vsi_id": "agent-vsi-us-south-001",
  "region": "us-south",
  "status": "online",
  "last_heartbeat": null,
  "capabilities_json": "[\"replication_monitor\", \"health_check\", \"failover_coordinator\"]",
  "account_id": "..."
}
```

Save the agent ID:

```bash
export AGENT_ID=$(curl -s -X POST $BASE_URL/api/v1/agents/register \
  -H "Content-Type: application/json" \
  -d '{
    "vsi_id": "agent-vsi-us-south-001",
    "region": "us-south",
    "account_id": "'$ACCOUNT_ID'",
    "capabilities": ["replication_monitor", "health_check", "failover_coordinator"]
  }' | jq -r '.id')
echo "AGENT_ID=$AGENT_ID"
```

### Step 12: List Agents

```bash
curl -s "$BASE_URL/api/v1/agents?account_id=$ACCOUNT_ID" | jq '.[] | {id, vsi_id, region, status}'
```

### Step 13: Send Heartbeat

Agents send periodic heartbeats to confirm they are alive:

```bash
curl -s -X POST $BASE_URL/api/v1/agents/$AGENT_ID/heartbeat | jq '{status, last_heartbeat}'
```

Expected response:

```json
{
  "status": "online",
  "last_heartbeat": "2026-02-26T13:00:00Z"
}
```

### Step 14: Dispatch a Command

Send a command to an agent:

```bash
curl -s -X POST $BASE_URL/api/v1/agents/$AGENT_ID/command \
  -H "Content-Type: application/json" \
  -d '{
    "command": "health_check",
    "params": {"target": "db-primary", "port": 5432}
  }' | jq
```

Expected response:

```json
{
  "status": "dispatched",
  "command": "health_check",
  "agent_id": "...",
  "message": "Command dispatched to agent"
}
```

### Step 15: Decommission an Agent

```bash
curl -s -X POST $BASE_URL/api/v1/agents/$AGENT_ID/decommission | jq '{status}'
```

Expected response:

```json
{
  "status": "decommissioned"
}
```

## Troubleshooting

**Standby provision fails:**
Ensure the application has resources assigned and is at critical or always_on tier.

**Continuous replication lag is null:**
The replication must be started (step 7) before lag metrics are available.

**Agent heartbeat returns 404:**
The agent may have been decommissioned. Register a new one.

## Next Steps

Continue to [Tutorial 11: Runbooks, Drift, and Alerts](11-runbooks-drift-alerts.md).
