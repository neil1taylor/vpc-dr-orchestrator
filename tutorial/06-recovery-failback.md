# Fail back an application with the DR Orchestrator

<!-- evidence: none -->

Return an application to its source region after a completed failover. Start the failback in the DR Orchestrator, confirm it, and verify the final state.

By the end of this tutorial you will have:

- A failback started and confirmed
- The application running again in its source region

![Return an application to its source region: The failback is started; The confirmation gate is confirmed; The application runs in its source region again.](images/06-recovery-failback.drawio.svg)

[Download the diagram](images/06-recovery-failback.drawio.svg) to open and edit it in draw.io. Grey labels are context that already exists; bold labels are what this tutorial sets up or runs.

1. The failback is started.
2. The confirmation gate is confirmed.
3. The application runs in its source region again.

## Before you begin

- [Fail over an application with the DR Orchestrator](05-recovery-failover.md) completed (failover completed successfully)
- Shell variables: `BASE_URL`, `APP_ID`, `EVENT_ID`

## Terms used in this tutorial

- **Failback**: Returning an application to its source region after a failover.
- **Recovery event**: The record the DR Orchestrator keeps for one failover or failback.

## Variable Recap

```bash
export BASE_URL=http://localhost:8080
export APP_ID=$(curl -s $BASE_URL/api/v1/applications | jq -r '.items[] | select(.name == "E-Commerce Platform") | .id')
# EVENT_ID from the completed failover in Tutorial 05
export EVENT_ID=$(curl -s "$BASE_URL/api/v1/recovery?application_id=$APP_ID" | jq -r '.items[] | select(.status == "completed" and .event_type == "failover") | .id' | head -1)
echo "EVENT_ID=$EVENT_ID"
```

## When to Failback

Failback is appropriate when:
- The primary site (source region) has been restored
- The root cause of the original disaster has been resolved
- You want to return the application to its original region

Failback reverses the failover: data is synchronized from the DR site back to the primary, and DNS is cut back to the original region.

## Step 1: Initiate Failback

```bash
curl -s -X POST $BASE_URL/api/v1/recovery/$EVENT_ID/failback/initiate | jq
```

Expected response:

```json
{
  "id": "...",
  "application_id": "...",
  "event_type": "failover",
  "status": "running",
  "progress_pct": 10,
  "narrative": "Failback initiated for E-Commerce Platform. Synchronizing data from us-east back to us-south...",
  "error_message": null,
  "created_at": "..."
}
```

The `status` returns to `running` as the failback process begins.

## Step 2: Monitor Failback Progress

```bash
curl -s $BASE_URL/api/v1/recovery/$EVENT_ID/failback/status | jq
```

Expected response (during execution):

```json
{
  "status": "running",
  "progress_pct": 50,
  "narrative": "Synchronizing data volumes from us-east to us-south. 3 of 5 volumes synced."
}
```

Failback stages:

| Progress | Stage |
|----------|-------|
| 0-20% | Validating primary site availability |
| 20-50% | Synchronizing data from DR site to primary |
| 50-70% | Verifying data consistency |
| 70-90% | Waiting for confirmation gate (DNS cutback) |
| 90-100% | Completing failback and cleaning up DR resources |

## Step 3: Confirm Failback

Like failover, failback pauses at a confirmation gate before DNS cutback:

```bash
curl -s -X POST $BASE_URL/api/v1/recovery/$EVENT_ID/failback/confirm | jq
```

Expected response:

```json
{
  "status": "confirmed",
  "message": "Failback step confirmed. Proceeding with DNS cutback to primary region."
}
```

## Step 4: Verify Failback Completion

```bash
curl -s $BASE_URL/api/v1/recovery/$EVENT_ID/failback/status | jq
```

Expected response:

```json
{
  "status": "completed",
  "progress_pct": 100,
  "narrative": "Failback completed successfully. E-Commerce Platform is now running in us-south (primary site)."
}
```

## Step 5: Cancel Failback (If Needed)

If you need to abort the failback while it is still in progress:

```bash
curl -s -X POST $BASE_URL/api/v1/recovery/$EVENT_ID/failback/cancel | jq
```

Expected response:

```json
{
  "id": "...",
  "application_id": "...",
  "event_type": "failover",
  "status": "running",
  "progress_pct": 50,
  "narrative": "Failback cancelled. Application remains running in us-east (DR site).",
  "error_message": null
}
```

After cancellation, the application continues running in the DR region. You can attempt failback again later.

## Step 6: Verify Application State

After a successful failback, check the application status:

```bash
curl -s $BASE_URL/api/v1/applications/$APP_ID | jq '{name, tier, source_region, target_region, confidence_score}'
```

Check the full recovery history:

```bash
curl -s "$BASE_URL/api/v1/recovery?application_id=$APP_ID" | jq '.items[] | {event_type, status, progress_pct, narrative}'
```

## Troubleshooting

**"No completed failover found":**
Failback requires a prior completed failover event. Complete Tutorial 05 first.

**Failback fails immediately:**
The mock provider may not simulate primary site failure. In real environments, ensure the primary region is accessible.

**EVENT_ID not found:**
Re-export using the command in the Variable Recap section. The EVENT_ID must reference a completed failover event.

## Next Steps

Continue to [Tutorial 07: Topology and Terraform](07-topology-and-terraform.md).
