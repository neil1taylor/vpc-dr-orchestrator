# Run sandbox DR tests and schedule recurring tests

<!-- evidence: none -->

Run a sandbox DR test for an application in the DR Orchestrator, follow its progress, read the results, and create a recurring test schedule.

By the end of this tutorial you will have:

- A sandbox test run and its results
- A recurring test schedule
- The test history listed

![Test DR in a sandbox without affecting production: A sandbox test starts from existing snapshots; The test recovers the application in a sandbox; Results and history are read; A recurring schedule repeats the test.](images/08-dr-testing.drawio.svg)

[Download the diagram](images/08-dr-testing.drawio.svg) to open and edit it in draw.io. Grey labels are context that already exists; bold labels are what this tutorial sets up or runs.

1. A sandbox test starts from existing snapshots.
2. The test recovers the application in a sandbox.
3. Results and history are read.
4. A recurring schedule repeats the test.

## Before you begin

- [Create DR applications and assign VPC resources to them](03-applications-and-resources.md) completed (application with assigned resources)
- Shell variables: `BASE_URL`, `APP_ID`

## Terms used in this tutorial

- **Sandbox test**: A recovery run in an isolated, temporary environment that does not affect production.
- **RTO**: Recovery time objective: how long recovery may take.
- **RPO**: Recovery point objective: how much data, measured in time, you can afford to lose.

## Variable Recap

```bash
export BASE_URL=http://localhost:8080
export APP_ID=$(curl -s $BASE_URL/api/v1/applications | jq -r '.items[] | select(.name == "E-Commerce Platform") | .id')
```

## Why Sandbox Testing Matters

DR plans that are never tested are unreliable. Sandbox testing validates your recovery configuration in an isolated environment without affecting production. The platform:

1. Clones the VPC topology into a temporary sandbox
2. Restores volumes from the latest snapshots
3. Provisions instances and networking
4. Measures actual RTO and RPO
5. Tears down the sandbox automatically

This gives you real data on whether your DR configuration meets its targets.

## Step 1: Run a Sandbox Test

```bash
curl -s -X POST $BASE_URL/api/v1/tests/$APP_ID/run | tee /tmp/response.json | jq
```

Expected response:

```json
{
  "id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  "application_id": "...",
  "test_type": "sandbox",
  "status": "running",
  "sandbox_vpc_id": "sandbox-vpc-001",
  "target_region": "us-east",
  "results_json": "{}",
  "rto_actual_seconds": null,
  "rpo_actual_seconds": null,
  "started_at": "2026-02-26T11:15:00Z",
  "completed_at": null,
  "auto_teardown": true,
  "created_at": "2026-02-26T11:15:00Z",
  "updated_at": "2026-02-26T11:15:00Z"
}
```

Save the test ID:

```bash
export TEST_ID=$(jq -r '.id' /tmp/response.json)
echo "TEST_ID=$TEST_ID"
```

## Step 2: Monitor Test Progress

```bash
curl -s $BASE_URL/api/v1/tests/$APP_ID/tests/$TEST_ID | jq '{status, rto_actual_seconds, rpo_actual_seconds, sandbox_vpc_id}'
```

Expected response (while running):

```json
{
  "status": "running",
  "rto_actual_seconds": null,
  "rpo_actual_seconds": null,
  "sandbox_vpc_id": "sandbox-vpc-001"
}
```

Once completed:

```json
{
  "status": "completed",
  "rto_actual_seconds": 1200,
  "rpo_actual_seconds": 3600,
  "sandbox_vpc_id": "sandbox-vpc-001"
}
```

Key metrics:
- `rto_actual_seconds`: How long recovery actually took (1200s = 20 minutes)
- `rpo_actual_seconds`: Age of the most recent snapshot used (3600s = 1 hour)
- `auto_teardown`: When `true`, the sandbox VPC is automatically destroyed after the test

Compare against the tier targets:
- **Critical tier** targets: RTO 15-30 min (900-1800s), RPO 15-60 min (900-3600s)
- An RTO of 1200s (20 min) is within the critical tier target

## Step 3: View Test Results

```bash
curl -s $BASE_URL/api/v1/tests/$APP_ID/tests/$TEST_ID | jq '.results_json | fromjson'
```

The `results_json` field contains detailed per-resource test outcomes.

## Step 4: View Test History

```bash
curl -s $BASE_URL/api/v1/tests/$APP_ID/history | jq '.[] | {id, status, rto_actual_seconds, rpo_actual_seconds, started_at}'
```

Expected response:

```json
[
  {
    "id": "...",
    "status": "completed",
    "rto_actual_seconds": 1200,
    "rpo_actual_seconds": 3600,
    "started_at": "2026-02-26T11:15:00Z"
  }
]
```

## Step 5: Create a Recurring Test Schedule

Automate DR testing on a regular cadence:

The weekly schedule:

```bash
curl -s -X POST $BASE_URL/api/v1/tests/$APP_ID/schedules \
  -H "Content-Type: application/json" \
  -d '{
    "schedule_type": "weekly",
    "test_type": "sandbox"
  }' | jq
```

Expected response:

```json
{
  "id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  "application_id": "...",
  "schedule_type": "weekly",
  "test_type": "sandbox",
  "next_run_at": "2026-03-05T02:00:00Z",
  "last_run_at": null,
  "enabled": true,
  "created_at": "2026-02-26T11:20:00Z",
  "updated_at": "2026-02-26T11:20:00Z"
}
```

The monthly schedule:

```bash
curl -s -X POST $BASE_URL/api/v1/tests/$APP_ID/schedules \
  -H "Content-Type: application/json" \
  -d '{
    "schedule_type": "monthly",
    "test_type": "sandbox"
  }' | jq
```

The quarterly schedule:

```bash
curl -s -X POST $BASE_URL/api/v1/tests/$APP_ID/schedules \
  -H "Content-Type: application/json" \
  -d '{
    "schedule_type": "quarterly",
    "test_type": "sandbox"
  }' | jq
```

## Step 6: List Test Schedules

```bash
curl -s $BASE_URL/api/v1/tests/$APP_ID/schedules | jq '.[] | {id, schedule_type, next_run_at, enabled}'
```

Expected response:

```json
[
  {
    "id": "...",
    "schedule_type": "weekly",
    "next_run_at": "2026-03-05T02:00:00Z",
    "enabled": true
  },
  {
    "id": "...",
    "schedule_type": "monthly",
    "next_run_at": "2026-03-26T02:00:00Z",
    "enabled": true
  }
]
```

## Step 7: Cancel a Running Test

If you need to abort a test:

```bash
curl -s -X POST $BASE_URL/api/v1/tests/$APP_ID/tests/$TEST_ID/cancel | jq '{status, rto_actual_seconds}'
```

Expected response:

```json
{
  "status": "failed",
  "rto_actual_seconds": null
}
```

Cancelled tests show `status: "failed"` and no RTO/RPO measurements.

## Step 8: View Recovery Test History

See tests that ran as part of recovery events:

```bash
curl -s $BASE_URL/api/v1/tests/$APP_ID/recovery-history | jq '.[] | {event_type, status, progress_pct}'
```

## Troubleshooting

**Test completes instantly with 0 RTO:**
In mock mode, tests may complete faster than real environments. The metrics are simulated.

**"No snapshots available" during test:**
The sandbox test needs snapshots to restore from. Create snapshots first (Tutorial 04).

**Schedule shows null next_run_at:**
The schedule may not be enabled. Check the `enabled` field.

## Next Steps

Continue to [Tutorial 09: Cost, Confidence, and Reports](09-cost-confidence-reports.md).
