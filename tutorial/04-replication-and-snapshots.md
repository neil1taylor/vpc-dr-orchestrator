# Schedule replication and copy snapshots across regions

Create a replication schedule for an application in the DR Orchestrator, take an on-demand snapshot, copy snapshots to the target region, and check RPO.

By the end of this tutorial you will have:

- A replication schedule for your application
- A snapshot copied to the target region
- An RPO compliance check for the application

![Copy snapshots across regions for DR: A replication schedule is created; Snapshots are taken; Snapshots are copied to the target region; The RPO is checked against the target.](images/04-replication-and-snapshots.drawio.svg)

[Download the diagram](images/04-replication-and-snapshots.drawio.svg) to open and edit it in draw.io. Grey labels are context that already exists; bold labels are what this tutorial sets up or runs.

1. A replication schedule is created.
2. Snapshots are taken.
3. Snapshots are copied to the target region.
4. The RPO is checked against the target.

## Before you begin

- [Create DR applications and assign VPC resources to them](03-applications-and-resources.md) completed (application with assigned resources)
- Shell variables: `BASE_URL`, `ACCOUNT_ID`, `APP_ID`

## Terms used in this tutorial

- **Snapshot**: A point-in-time copy of a volume.
- **Cross-region copy**: Copying a snapshot to the region where the application would be recovered.
- **RPO**: Recovery point objective: how much data, measured in time, you can afford to lose.

## Variable Recap

```bash
export BASE_URL=http://localhost:8080
export ACCOUNT_ID=$(curl -s $BASE_URL/api/v1/settings/accounts | jq -r '.[0].id')
export APP_ID=$(curl -s $BASE_URL/api/v1/applications | jq -r '.items[] | select(.name == "E-Commerce Platform") | .id')
```

## Step 1: Create a Replication Schedule

The schedule interval is automatically derived from the application's DR tier:

| Tier | Snapshot Interval |
|------|-------------------|
| essential | Every 24 hours |
| business | Every 4 hours |
| critical | Every 1 hour |
| always_on | Every 15 minutes |

```bash
curl -s -X POST $BASE_URL/api/v1/replication/schedules \
  -H "Content-Type: application/json" \
  -d '{
    "application_id": "'$APP_ID'"
  }' | jq
```

Expected response:

```json
{
  "id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  "application_id": "...",
  "status": "active",
  "rpo_target_hours": 1.0,
  "snapshot_interval_hours": 1.0,
  "last_snapshot_at": null,
  "next_snapshot_at": "2026-02-26T11:00:00Z",
  "target_region": "us-east"
}
```

Since the E-Commerce Platform is `critical` tier, the RPO target is 1 hour and snapshots are scheduled hourly.

Save the schedule ID:

```bash
export SCHEDULE_ID=$(curl -s -X POST $BASE_URL/api/v1/replication/schedules \
  -H "Content-Type: application/json" \
  -d '{
    "application_id": "'$APP_ID'"
  }' | jq -r '.id')
echo "SCHEDULE_ID=$SCHEDULE_ID"
```

## Step 2: View Replication Status

```bash
curl -s $BASE_URL/api/v1/replication/$APP_ID | jq
```

Expected response:

```json
{
  "application_id": "...",
  "application_name": "E-Commerce Platform",
  "status": "active",
  "last_snapshot_at": null,
  "next_snapshot_at": "2026-02-26T11:00:00Z",
  "rpo_target_hours": 1.0,
  "rpo_actual_hours": null
}
```

Key fields:
- `rpo_target_hours`: The RPO goal based on the tier
- `rpo_actual_hours`: How long since the last snapshot (null if no snapshots yet)
- `next_snapshot_at`: When the next scheduled snapshot will occur

## Step 3: List All Replication Statuses

```bash
curl -s $BASE_URL/api/v1/replication | jq '.[] | {application_name, status, rpo_target_hours, rpo_actual_hours}'
```

## Step 4: Take an On-Demand Snapshot

Don't wait for the schedule — capture a snapshot immediately:

```bash
curl -s -X POST $BASE_URL/api/v1/replication/snapshots \
  -H "Content-Type: application/json" \
  -d '{
    "application_id": "'$APP_ID'"
  }' | jq
```

Expected response:

```json
[
  {
    "id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
    "resource_id": "...",
    "snapshot_crn": "crn:v1:bluemix:public:is:us-south:...:snapshot:...",
    "status": "available",
    "region": "us-south",
    "size_gb": 100,
    "captured_at": "2026-02-26T10:30:00Z",
    "copied_to_region": null
  },
  {
    "id": "...",
    "resource_id": "...",
    "snapshot_crn": "crn:v1:bluemix:public:is:us-south:...:snapshot:...",
    "status": "available",
    "region": "us-south",
    "size_gb": 500,
    "captured_at": "2026-02-26T10:30:00Z",
    "copied_to_region": null
  }
]
```

One snapshot is created per block storage volume attached to the application's resources. The `copied_to_region` field is `null` because the snapshots exist only in the source region so far.

## Step 5: Copy Snapshots Cross-Region

Copy all snapshots for the application to the target region:

```bash
curl -s -X POST $BASE_URL/api/v1/replication/$APP_ID/copy-cross-region | jq
```

Expected response:

```json
[
  {
    "id": "...",
    "resource_id": "...",
    "snapshot_crn": "crn:v1:bluemix:public:is:us-east:...:snapshot:...",
    "status": "available",
    "region": "us-east",
    "size_gb": 100,
    "captured_at": "2026-02-26T10:30:00Z",
    "copied_to_region": "us-east"
  },
  {
    "id": "...",
    "resource_id": "...",
    "snapshot_crn": "crn:v1:bluemix:public:is:us-east:...:snapshot:...",
    "status": "available",
    "region": "us-east",
    "size_gb": 500,
    "captured_at": "2026-02-26T10:30:00Z",
    "copied_to_region": "us-east"
  }
]
```

Now `copied_to_region` shows `us-east`, confirming the snapshots are replicated to the DR target region.

## Step 6: Verify Replication Status After Snapshots

```bash
curl -s $BASE_URL/api/v1/replication/$APP_ID | jq '{status, rpo_target_hours, rpo_actual_hours, last_snapshot_at}'
```

Expected response:

```json
{
  "status": "active",
  "rpo_target_hours": 1.0,
  "rpo_actual_hours": 0.1,
  "last_snapshot_at": "2026-02-26T10:30:00Z"
}
```

The `rpo_actual_hours` is now populated and is now filled in. A value under 1 meets the 1-hour target.

## Step 7: Check RPO Compliance

Run an RPO compliance check across all applications. This generates alerts for any application whose actual RPO exceeds its target:

```bash
curl -s -X POST $BASE_URL/api/v1/alerts/check-rpo | jq
```

Expected response:

```json
[
  {
    "id": "...",
    "application_id": "...",
    "severity": "warning",
    "title": "RPO Target Exceeded",
    "message": "Internal Wiki: RPO actual (26.5h) exceeds target (24.0h)",
    "status": "active"
  }
]
```

Applications with recent snapshots will be compliant. Applications without snapshots (like the Internal Wiki, if no schedule was created) may generate RPO violation alerts.

### Real IBM Cloud

View snapshots in the IBM Cloud CLI:

```bash
ibmcloud is snapshots --output json | jq '.[] | {name, status, source_volume: .source_volume.name, created_at}'
```

View cross-region snapshot copies:

```bash
ibmcloud is snapshot-copies <snapshot-id> --output json | jq
```

## Troubleshooting

**"Application not found" when creating schedule:**
Ensure `APP_ID` is set correctly. Re-run the export command from the variable recap.

**Snapshots return empty array:**
The application may have no resources with block storage volumes assigned. Assign resources first (Tutorial 03).

**RPO check returns no alerts:**
All applications are within their RPO targets. This is the healthy state.

## Next Steps

Continue to [Tutorial 05: Recovery — Failover](05-recovery-failover.md).
