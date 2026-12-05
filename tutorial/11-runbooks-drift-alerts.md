# Generate runbooks and manage drift and alerts

Generate and optimize AI runbooks in the DR Orchestrator, check configuration drift, and acknowledge and resolve alerts raised for your applications.

By the end of this tutorial you will have:

- A generated and optimized runbook
- Drift status and history for an application
- Alerts acknowledged and resolved

![Generate runbooks and manage drift and alerts: A runbook is generated and optimized; Drift is checked; Alerts are acknowledged and resolved.](images/11-runbooks-drift-alerts.drawio.svg)

[Download the diagram](images/11-runbooks-drift-alerts.drawio.svg) to open and edit it in draw.io. Grey labels are context that already exists; bold labels are what this tutorial sets up or runs.

1. A runbook is generated and optimized.
2. Drift is checked.
3. Alerts are acknowledged and resolved.

## Before you begin

- [Create DR applications and assign VPC resources to them](03-applications-and-resources.md) completed (applications exist)
- Shell variables: `BASE_URL`, `ACCOUNT_ID`, `APP_ID`

## Terms used in this tutorial

- **Runbook**: An ordered list of recovery steps for an application.
- **Drift**: A difference between the protected application's current configuration and the one the DR plan was built for.
- **Alert**: A notice the DR Orchestrator raises when something needs attention.

## Variable Recap

```bash
export BASE_URL=http://localhost:8080
export ACCOUNT_ID=$(curl -s $BASE_URL/api/v1/settings/accounts | jq -r '.[0].id')
export APP_ID=$(curl -s $BASE_URL/api/v1/applications | jq -r '.items[] | select(.name == "E-Commerce Platform") | .id')
```

---

## AI Runbooks

Runbooks are step-by-step recovery procedures tailored to an application's tier, resources, and configuration. The AI engine (powered by watsonx.ai in production, mock responses in dev) generates these automatically.

### Step 1: Generate a Runbook

```bash
curl -s -X POST $BASE_URL/api/v1/reports/ai/generate-runbook/$APP_ID | jq
```

Expected response:

```json
{
  "runbook_id": "rb-001",
  "application_id": "...",
  "application_name": "E-Commerce Platform",
  "tier": "critical",
  "generated_at": "2026-02-26T13:00:00Z",
  "steps": [
    {
      "order": 1,
      "title": "Validate Snapshot Availability",
      "description": "Verify that snapshots for all 5 volumes are available and less than 1 hour old (critical tier RPO).",
      "command": "GET /api/v1/replication/{app_id}",
      "expected_outcome": "rpo_actual_hours < 1.0"
    },
    {
      "order": 2,
      "title": "Initiate Cross-Region Snapshot Copy",
      "description": "Copy all snapshots to the target region (us-east) if not already copied.",
      "command": "POST /api/v1/replication/{app_id}/copy-cross-region",
      "expected_outcome": "All snapshots copied to us-east"
    },
    {
      "order": 3,
      "title": "Activate Standby Infrastructure",
      "description": "Start stopped standby instances in us-east.",
      "command": "POST /api/v1/applications/{app_id}/standby/activate",
      "expected_outcome": "All standby VSIs in running state"
    },
    {
      "order": 4,
      "title": "Execute Failover",
      "description": "Initiate the failover workflow with DNS cutover confirmation gate.",
      "command": "POST /api/v1/recovery",
      "expected_outcome": "Recovery event created with status running"
    },
    {
      "order": 5,
      "title": "Confirm DNS Cutover",
      "description": "After verifying target environment health, confirm the DNS cutover gate.",
      "command": "POST /api/v1/recovery/{event_id}/confirm",
      "expected_outcome": "DNS updated, traffic routing to us-east"
    }
  ]
}
```

Save the runbook ID:

```bash
export RUNBOOK_ID=$(curl -s -X POST $BASE_URL/api/v1/reports/ai/generate-runbook/$APP_ID | jq -r '.runbook_id')
echo "RUNBOOK_ID=$RUNBOOK_ID"
```

### Step 2: Optimize a Runbook

Get AI suggestions for improving an existing runbook:

```bash
curl -s -X POST $BASE_URL/api/v1/reports/ai/optimize-runbook/$RUNBOOK_ID | jq
```

Expected response:

```json
{
  "runbook_id": "rb-001",
  "optimizations": [
    {
      "step": 1,
      "suggestion": "Add a pre-check for cross-region snapshot copy status before validation to avoid delays.",
      "priority": "medium"
    },
    {
      "step": 4,
      "suggestion": "Include a health check of standby instances before initiating failover to catch boot failures early.",
      "priority": "high"
    }
  ],
  "estimated_rto_improvement_pct": 15
}
```

### Step 3: Explain Recovery Plan

Get a natural-language explanation of the recovery plan:

```bash
curl -s $BASE_URL/api/v1/reports/ai/explain-plan/$APP_ID | jq
```

Expected response:

```json
{
  "application_name": "E-Commerce Platform",
  "tier": "critical",
  "explanation": "The E-Commerce Platform is protected at the Critical tier with an RPO target of 1 hour and RTO target of 30 minutes. The recovery strategy uses hourly block storage snapshots replicated to us-east, with standby VSIs pre-provisioned in stopped state. During failover, snapshots are restored to standby volumes, instances are started, and DNS is cut over after human confirmation. The current confidence score of 85% reflects strong replication coverage with room for improvement in testing frequency.",
  "risks": [
    "Last DR test was 2 days ago — weekly testing is due",
    "One resource (cache-server) has no snapshot schedule"
  ]
}
```

---

## Drift Detection

Drift detection compares the current state of source and target resources against the expected configuration, identifying discrepancies that could impact recovery.

### Step 4: Check Drift Status

```bash
curl -s $BASE_URL/api/v1/applications/$APP_ID/drift | jq
```

Expected response:

```json
{
  "application_id": "...",
  "application_name": "E-Commerce Platform",
  "drift_detected": true,
  "checked_at": "2026-02-26T13:15:00Z",
  "drifts": [
    {
      "resource_name": "web-server-1",
      "drift_type": "security_group_mismatch",
      "expected": "web-sg: ports 80, 443",
      "actual": "web-sg: ports 80, 443, 8080",
      "severity": "warning"
    },
    {
      "resource_name": "db-primary",
      "drift_type": "snapshot_age",
      "expected": "< 1 hour",
      "actual": "2.5 hours",
      "severity": "critical"
    }
  ]
}
```

### Step 5: View Drift History

```bash
curl -s $BASE_URL/api/v1/applications/$APP_ID/drift/history | jq
```

Expected response:

```json
[
  {
    "checked_at": "2026-02-26T13:15:00Z",
    "drift_detected": true,
    "drift_count": 2
  },
  {
    "checked_at": "2026-02-25T13:15:00Z",
    "drift_detected": false,
    "drift_count": 0
  }
]
```

---

## Alert Management

Alerts are generated by RPO checks, drift detection, failed tests, and other monitoring activities.

### Step 6: List Active Alerts

```bash
curl -s "$BASE_URL/api/v1/alerts?status=active" | jq '.[] | {id, severity, title, status}'
```

Expected response:

```json
[
  {
    "id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
    "severity": "critical",
    "title": "RPO Target Exceeded",
    "status": "active"
  },
  {
    "id": "...",
    "severity": "warning",
    "title": "Security Group Drift Detected",
    "status": "active"
  }
]
```

Filter by severity:

```bash
curl -s "$BASE_URL/api/v1/alerts?severity=critical" | jq
```

Filter by application:

```bash
curl -s "$BASE_URL/api/v1/alerts?application_id=$APP_ID" | jq
```

### Step 7: Acknowledge an Alert

Save an alert ID and acknowledge it:

```bash
export ALERT_ID=$(curl -s "$BASE_URL/api/v1/alerts?status=active" | jq -r '.[0].id')

curl -s -X POST $BASE_URL/api/v1/alerts/$ALERT_ID/acknowledge \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "00000000-0000-0000-0000-000000000001"
  }' | jq '{id, status, title}'
```

Expected response:

```json
{
  "id": "...",
  "status": "acknowledged",
  "title": "RPO Target Exceeded"
}
```

### Step 8: Resolve an Alert

```bash
curl -s -X POST $BASE_URL/api/v1/alerts/$ALERT_ID/resolve | jq '{id, status}'
```

Expected response:

```json
{
  "id": "...",
  "status": "resolved"
}
```

### Step 9: Run RPO Compliance Check

Trigger an RPO check that generates alerts for non-compliant applications:

```bash
curl -s -X POST $BASE_URL/api/v1/alerts/check-rpo | jq '.[] | {application_id, severity, title}'
```

---

## Anomaly Detection

The anomaly detection system identifies unusual patterns in resource behavior — storage growth spikes, unusual snapshot failure rates, or unexpected performance changes.

### Step 10: Trigger Anomaly Detection

```bash
curl -s -X POST $BASE_URL/api/v1/reports/anomalies/detect | jq
```

Expected response:

```json
{
  "anomalies_detected": 2,
  "scan_completed_at": "2026-02-26T13:30:00Z"
}
```

### Step 11: List Anomalies

```bash
curl -s $BASE_URL/api/v1/reports/anomalies | jq
```

Filter by application:

```bash
curl -s "$BASE_URL/api/v1/reports/anomalies?application_id=$APP_ID" | jq
```

Show only unresolved:

```bash
curl -s "$BASE_URL/api/v1/reports/anomalies?resolved=false" | jq
```

### Step 12: Resolve an Anomaly

```bash
export ANOMALY_ID=$(curl -s "$BASE_URL/api/v1/reports/anomalies?resolved=false" | jq -r '.[0].id // empty')

if [ -n "$ANOMALY_ID" ]; then
  curl -s -X POST $BASE_URL/api/v1/reports/anomalies/$ANOMALY_ID/resolve | jq
else
  echo "No unresolved anomalies found"
fi
```

### Step 13: Update Baselines

Recalculate baseline metrics used for anomaly detection:

```bash
curl -s -X POST $BASE_URL/api/v1/reports/anomalies/update-baselines | jq
```

### Step 14: View Resource Baselines

```bash
export RESOURCE_ID=$(curl -s "$BASE_URL/api/v1/resources?account_id=$ACCOUNT_ID&resource_type=vsi" | jq -r '.items[0].id')

curl -s $BASE_URL/api/v1/reports/anomalies/baselines/$RESOURCE_ID | jq
```

Expected response:

```json
{
  "resource_id": "...",
  "metrics": {
    "cpu_utilization": { "mean": 45.2, "stddev": 12.3, "p95": 68.5 },
    "memory_utilization": { "mean": 62.1, "stddev": 8.7, "p95": 78.3 },
    "disk_iops": { "mean": 3200, "stddev": 800, "p95": 4500 }
  },
  "updated_at": "2026-02-26T13:35:00Z"
}
```

## Troubleshooting

**AI runbook returns generic content:**
Without a real watsonx.ai connection, responses are templates. Connect watsonx.ai for application-specific runbooks.

**No drift detected:**
In mock mode, drift may be simulated inconsistently. In production, drift detection compares real infrastructure state.

**No alerts found:**
Run `POST /api/v1/alerts/check-rpo` to generate RPO alerts, or run drift detection to generate drift alerts.

## Next Steps

Continue to [Tutorial 12: Integrations, MSP, and Settings](12-integrations-msp-settings.md).
