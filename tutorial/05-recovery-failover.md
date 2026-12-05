# Fail over an application with the DR Orchestrator

Start a failover for an application in the DR Orchestrator, follow its progress as a plain-language narrative, confirm the safety gate, and cancel if needed.

By the end of this tutorial you will have:

- A failover started, monitored and completed
- The confirmation gate confirmed
- The recovery timeline and event list reviewed

![A failover from us-south to us-east: the DR Orchestrator receives the request, snapshots are copied to us-east, volumes are restored, VSIs are provisioned, and DNS is cut over.](images/failover.drawio.svg)

[Download the diagram](images/failover.drawio.svg) to open and edit it in draw.io. Grey labels are resources that already exist in us-south; bold labels are what this tutorial runs.

1. The failover request starts a recovery event.
2. Volumes are restored from snapshots in us-east.
3. VSIs are provisioned in us-east.
4. DNS is cut over after you confirm the gate.

## Before you begin

- [Schedule replication and copy snapshots across regions](04-replication-and-snapshots.md) completed (replication schedule active, snapshots taken)
- Shell variables: `BASE_URL`, `ACCOUNT_ID`, `APP_ID`

## Terms used in this tutorial

- **Failover**: Moving an application from its source region to the target region.
- **Confirmation gate**: A pause before DNS cutover where a person must approve the next stage.
- **Recovery event**: The record the DR Orchestrator keeps for one failover or failback.

## Variable Recap

```bash
export BASE_URL=http://localhost:8080
export ACCOUNT_ID=$(curl -s $BASE_URL/api/v1/settings/accounts | jq -r '.[0].id')
export APP_ID=$(curl -s $BASE_URL/api/v1/applications | jq -r '.items[] | select(.name == "E-Commerce Platform") | .id')
```

## Failover Checklist

Before initiating failover, verify:

- Application has assigned resources (Tutorial 03)
- Replication schedule is active (Tutorial 04)
- At least one snapshot exists (Tutorial 04)

```bash
# Quick check
curl -s $BASE_URL/api/v1/applications/$APP_ID | jq '{name, tier, confidence_score}'
curl -s $BASE_URL/api/v1/replication/$APP_ID | jq '{status, rpo_actual_hours, last_snapshot_at}'
```

## Step 1: Initiate Failover

```bash
curl -s -X POST $BASE_URL/api/v1/recovery \
  -H "Content-Type: application/json" \
  -d '{
    "application_id": "'$APP_ID'",
    "event_type": "failover",
    "target_region": "us-east"
  }' | jq
```

Expected response:

```json
{
  "id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  "application_id": "...",
  "event_type": "failover",
  "status": "running",
  "progress_pct": 10,
  "narrative": "Failover initiated for E-Commerce Platform. Validating snapshot availability in us-south...",
  "error_message": null,
  "created_at": "2026-02-26T10:45:00Z"
}
```

Save the recovery event ID:

```bash
export EVENT_ID=$(curl -s -X POST $BASE_URL/api/v1/recovery \
  -H "Content-Type: application/json" \
  -d '{
    "application_id": "'$APP_ID'",
    "event_type": "failover",
    "target_region": "us-east"
  }' | jq -r '.id')
echo "EVENT_ID=$EVENT_ID"
```

## Step 2: Monitor Failover Progress

Poll the recovery event to see the narrative progress:

```bash
curl -s $BASE_URL/api/v1/recovery/$EVENT_ID | jq '{status, progress_pct, narrative}'
```

Expected response (during execution):

```json
{
  "status": "running",
  "progress_pct": 45,
  "narrative": "Restoring volumes from snapshots in us-east. 3 of 5 volumes restored. Provisioning VSIs..."
}
```

The `narrative` field provides a human-readable description of what is happening at each stage:

| Progress | Stage |
|----------|-------|
| 0-10% | Validating prerequisites and snapshot availability |
| 10-30% | Copying snapshots to target region |
| 30-50% | Restoring volumes from snapshots |
| 50-70% | Provisioning compute instances |
| 70-85% | Configuring networking (security groups, load balancers) |
| 85-95% | Waiting for confirmation gate (DNS cutover) |
| 95-100% | Completing failover and updating status |

## Step 3: Understanding Confirmation Gates

At the 85-95% progress mark, the failover pauses at a **confirmation gate**. This is a safety mechanism that requires human approval before cutting over DNS — the point of no return.

Check if the recovery is waiting for confirmation:

```bash
curl -s $BASE_URL/api/v1/recovery/$EVENT_ID | jq '{status, progress_pct, narrative}'
```

When waiting at the gate:

```json
{
  "status": "running",
  "progress_pct": 90,
  "narrative": "Infrastructure provisioned in us-east. Waiting for confirmation to proceed with DNS cutover."
}
```

## Step 4: Confirm the Gate

After verifying the target environment is ready, confirm the gate:

```bash
curl -s -X POST $BASE_URL/api/v1/recovery/$EVENT_ID/confirm | jq
```

Expected response:

```json
{
  "status": "confirmed",
  "message": "Recovery step confirmed. Proceeding with DNS cutover."
}
```

## Step 5: Verify Completion

After confirmation, the failover completes:

```bash
curl -s $BASE_URL/api/v1/recovery/$EVENT_ID | jq '{status, progress_pct, narrative}'
```

Expected response:

```json
{
  "status": "completed",
  "progress_pct": 100,
  "narrative": "Failover completed successfully. E-Commerce Platform is now running in us-east. DNS records updated."
}
```

## Step 6: View Recovery Timeline

Get a natural-language timeline of every step in the recovery:

```bash
curl -s $BASE_URL/api/v1/recovery/$APP_ID/timeline | jq
```

Expected response:

```json
{
  "items": [
    {
      "timestamp": "2026-02-26T10:45:00Z",
      "event_type": "failover",
      "label": "Failover Initiated",
      "resource_name": "E-Commerce Platform",
      "snapshot_id": null,
      "annotation": "Target region: us-east"
    },
    {
      "timestamp": "2026-02-26T10:46:30Z",
      "event_type": "snapshot_restore",
      "label": "Volume Restored",
      "resource_name": "web-server-1-boot",
      "snapshot_id": "snap-abc123",
      "annotation": "100 GB restored in 90 seconds"
    },
    {
      "timestamp": "2026-02-26T10:48:00Z",
      "event_type": "vsi_provision",
      "label": "Instance Provisioned",
      "resource_name": "web-server-1",
      "snapshot_id": null,
      "annotation": "bx2-4x16 in us-east-1"
    },
    {
      "timestamp": "2026-02-26T10:50:00Z",
      "event_type": "dns_cutover",
      "label": "DNS Cutover Complete",
      "resource_name": "E-Commerce Platform",
      "snapshot_id": null,
      "annotation": "Traffic now routing to us-east"
    }
  ],
  "total": 4
}
```

## Step 7: Cancel a Recovery (Optional)

If you need to abort a failover that is still in progress:

```bash
curl -s -X POST $BASE_URL/api/v1/recovery/$EVENT_ID/cancel | jq '{status, narrative}'
```

Expected response:

```json
{
  "status": "failed",
  "narrative": "Failover cancelled by user. Rolling back provisioned resources in us-east."
}
```

> **Note:** Cancellation is only possible while the recovery is `running`. Once `completed`, you must use failback (Tutorial 06).

## Step 8: List All Recovery Events

View all recovery events for an application:

```bash
curl -s "$BASE_URL/api/v1/recovery?application_id=$APP_ID" | jq '.items[] | {id, event_type, status, progress_pct}'
```

List all recovery events across all applications:

```bash
curl -s $BASE_URL/api/v1/recovery | jq '.items[] | {id, application_id, event_type, status}'
```

## Troubleshooting

**"No snapshots available" error:**
Run an on-demand snapshot first: `POST /api/v1/replication/snapshots` (Tutorial 04, step 4).

**Recovery stuck at 0%:**
Check the application has resources assigned. A failover with no resources has nothing to recover.

**Cannot cancel a completed recovery:**
Use failback instead (Tutorial 06). Cancellation only works on in-progress recoveries.

## Next Steps

Continue to [Tutorial 06: Recovery — Failback](06-recovery-failback.md).
