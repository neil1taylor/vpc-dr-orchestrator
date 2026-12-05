# View DR costs, dashboards and reports in the DR Orchestrator

Estimate DR costs per application, compare tiers, read the dashboards, and generate executive and compliance reports with the DR Orchestrator API.

By the end of this tutorial you will have:

- A cost breakdown and tier comparison
- The dashboard and summary views
- Executive and compliance reports generated

![Read DR costs, dashboards and reports: Costs are estimated per application; The dashboard and summaries are read; Reports are generated.](images/09-cost-confidence-reports.drawio.svg)

[Download the diagram](images/09-cost-confidence-reports.drawio.svg) to open and edit it in draw.io. Grey labels are context that already exists; bold labels are what this tutorial sets up or runs.

1. Costs are estimated per application.
2. The dashboard and summaries are read.
3. Reports are generated.

## Before you begin

- [Create DR applications and assign VPC resources to them](03-applications-and-resources.md) completed (applications with resources)
- Shell variables: `BASE_URL`, `ACCOUNT_ID`, `APP_ID`

## Terms used in this tutorial

- **Confidence score**: The DR Orchestrator's rating of how ready an application is to recover.
- **Compliance report**: A report that checks applications against their recovery targets.

## Variable Recap

```bash
export BASE_URL=http://localhost:8080
export ACCOUNT_ID=$(curl -s $BASE_URL/api/v1/settings/accounts | jq -r '.[0].id')
export APP_ID=$(curl -s $BASE_URL/api/v1/applications | jq -r '.items[] | select(.name == "E-Commerce Platform") | .id')
```

---

## Cost Estimation

### Step 1: Per-Application Cost Breakdown

```bash
curl -s $BASE_URL/api/v1/applications/$APP_ID/cost | jq
```

Expected response:

```json
{
  "application_id": "...",
  "application_name": "E-Commerce Platform",
  "tier": "critical",
  "breakdown": {
    "snapshot_storage": {
      "description": "Block storage snapshots",
      "monthly": 45.00
    },
    "cross_region_transfer": {
      "description": "Cross-region snapshot copy",
      "monthly": 12.50
    },
    "standby_infrastructure": {
      "description": "Standby VSIs (stopped)",
      "monthly": 85.00
    },
    "standby_volumes": {
      "description": "Standby block storage volumes",
      "monthly": 30.00
    }
  },
  "total_monthly": 172.50,
  "currency": "USD"
}
```

The breakdown varies by tier — essential tier has only snapshot costs, while critical/always_on include standby infrastructure.

### Step 2: Compare Tier Costs

See what the application would cost at each tier:

```bash
curl -s $BASE_URL/api/v1/applications/$APP_ID/cost/compare | jq
```

Expected response:

```json
[
  { "tier": "essential", "total_monthly": 25.00, "is_current": false },
  { "tier": "business", "total_monthly": 55.00, "is_current": false },
  { "tier": "critical", "total_monthly": 172.50, "is_current": true },
  { "tier": "always_on", "total_monthly": 450.00, "is_current": false }
]
```

The `is_current` flag marks the application's current tier.

---

## Dashboard and Summaries

### Step 3: DR Dashboard

```bash
curl -s $BASE_URL/api/v1/reports/dashboard | jq
```

Expected response:

```json
{
  "total_applications": 4,
  "protected_applications": 3,
  "at_risk_applications": 1,
  "average_confidence": 64.25,
  "active_alerts": 2,
  "upcoming_tests": 1,
  "estimated_monthly_cost": 650.00
}
```

This is the top-level summary that powers the main dashboard UI.

### Step 4: Total Cost Summary

```bash
curl -s $BASE_URL/api/v1/reports/cost-summary | jq
```

Expected response:

```json
{
  "total_monthly": 650.00,
  "application_costs": [
    {
      "application_id": "...",
      "application_name": "E-Commerce Platform",
      "tier": "critical",
      "total_monthly": 172.50,
      "currency": "USD"
    },
    {
      "application_id": "...",
      "application_name": "Internal Wiki",
      "tier": "essential",
      "total_monthly": 25.00,
      "currency": "USD"
    },
    {
      "application_id": "...",
      "application_name": "Payment Gateway",
      "tier": "always_on",
      "total_monthly": 450.00,
      "currency": "USD"
    }
  ],
  "currency": "USD"
}
```

### Step 5: Readiness Breakdown

```bash
curl -s $BASE_URL/api/v1/reports/readiness/$APP_ID | jq
```

Expected response:

```json
{
  "total_score": 85,
  "components": {
    "resources": {
      "label": "Resource Assignment",
      "score": 20,
      "max": 20,
      "details": "All recommended resources assigned"
    },
    "replication": {
      "label": "Replication Status",
      "score": 20,
      "max": 25,
      "details": "Replication schedule active, last snapshot 45 minutes ago"
    },
    "testing": {
      "label": "DR Testing",
      "score": 20,
      "max": 25,
      "details": "Last test passed 2 days ago"
    },
    "topology": {
      "label": "Topology Cloning",
      "score": 25,
      "max": 30,
      "details": "Target region topology fully provisioned"
    }
  },
  "application_id": "...",
  "application_name": "E-Commerce Platform",
  "tier": "critical"
}
```

### Step 6: Compliance Report

```bash
curl -s $BASE_URL/api/v1/reports/compliance | jq
```

Expected response:

```json
[
  {
    "application_name": "E-Commerce Platform",
    "tier": "critical",
    "rpo_target": "1h",
    "rpo_actual": "45m",
    "rto_target": "30m",
    "last_test_date": "2026-02-24",
    "compliant": true
  },
  {
    "application_name": "Internal Wiki",
    "tier": "essential",
    "rpo_target": "24h",
    "rpo_actual": "26h",
    "rto_target": "8h",
    "last_test_date": null,
    "compliant": false
  }
]
```

---

## Generated Reports

### Step 7: Generate an Executive Report

```bash
curl -s -X POST $BASE_URL/api/v1/reports/generate/executive \
  -H "Content-Type: application/json" \
  -d '{
    "account_id": "'$ACCOUNT_ID'"
  }' | jq '{id, report_type, title, generated_at}'
```

Expected response:

```json
{
  "id": "rpt-exec-001",
  "report_type": "executive",
  "title": "Executive DR Summary - February 2026",
  "generated_at": "2026-02-26T12:00:00Z"
}
```

Save the report ID:

```bash
export REPORT_ID=$(curl -s -X POST $BASE_URL/api/v1/reports/generate/executive \
  -H "Content-Type: application/json" \
  -d '{"account_id": "'$ACCOUNT_ID'"}' | jq -r '.id')
echo "REPORT_ID=$REPORT_ID"
```

### Step 8: Generate a Compliance Report

```bash
curl -s -X POST $BASE_URL/api/v1/reports/generate/compliance \
  -H "Content-Type: application/json" \
  -d '{"account_id": "'$ACCOUNT_ID'"}' | jq '{id, report_type, title}'
```

### Step 9: Generate a Cost Report

```bash
curl -s -X POST $BASE_URL/api/v1/reports/generate/cost \
  -H "Content-Type: application/json" \
  -d '{"account_id": "'$ACCOUNT_ID'"}' | jq '{id, report_type, title}'
```

### Step 10: List Generated Reports

```bash
curl -s "$BASE_URL/api/v1/reports/generated?account_id=$ACCOUNT_ID" | jq '.[] | {id, report_type, title, generated_at}'
```

Filter by report type:

```bash
curl -s "$BASE_URL/api/v1/reports/generated?account_id=$ACCOUNT_ID&report_type=executive" | jq
```

### Step 11: View a Generated Report

```bash
curl -s $BASE_URL/api/v1/reports/generated/$REPORT_ID | jq
```

### Step 12: Download as PDF

```bash
curl -s "$BASE_URL/api/v1/reports/generated/$REPORT_ID/download?format=pdf" -o report.pdf
echo "Downloaded report.pdf ($(wc -c < report.pdf) bytes)"
```

Or download as JSON:

```bash
curl -s "$BASE_URL/api/v1/reports/generated/$REPORT_ID/download?format=json" | jq
```

---

## Metrics

### Step 13: Snapshot Metrics

```bash
curl -s "$BASE_URL/api/v1/reports/metrics/snapshots?account_id=$ACCOUNT_ID" | jq
```

Expected response:

```json
{
  "total_snapshots": 24,
  "available": 20,
  "failed": 1,
  "pending": 3,
  "last_24h": 8,
  "last_1h": 2,
  "success_rate": 0.96
}
```

### Step 14: Storage Metrics

```bash
curl -s "$BASE_URL/api/v1/reports/metrics/storage?account_id=$ACCOUNT_ID" | jq
```

Expected response:

```json
{
  "total_storage_gb": 2500,
  "recent_7d_gb": 400,
  "previous_7d_gb": 350,
  "growth_gb": 50,
  "growth_trend": "increasing"
}
```

### Step 15: Agent Health Metrics

```bash
curl -s "$BASE_URL/api/v1/reports/metrics/agents?account_id=$ACCOUNT_ID" | jq
```

Expected response:

```json
{
  "total_agents": 2,
  "online": 1,
  "offline": 1,
  "avg_heartbeat_age_seconds": 120.0,
  "agents": [
    {
      "id": "...",
      "vsi_id": "agent-vsi-001",
      "region": "us-south",
      "status": "online",
      "last_heartbeat": "2026-02-26T11:58:00Z"
    }
  ]
}
```

### Step 16: Event Timeline

```bash
curl -s "$BASE_URL/api/v1/reports/metrics/events?account_id=$ACCOUNT_ID" | jq '.[:3]'
```

Expected response:

```json
[
  {
    "timestamp": "2026-02-26T11:15:00Z",
    "event_type": "test",
    "subtype": "sandbox",
    "title": "DR Test Completed",
    "application_name": "E-Commerce Platform",
    "status": "completed",
    "severity": "info"
  },
  {
    "timestamp": "2026-02-26T10:45:00Z",
    "event_type": "recovery",
    "subtype": "failover",
    "title": "Failover Completed",
    "application_name": "E-Commerce Platform",
    "status": "completed",
    "severity": "critical"
  }
]
```

---

## AI Cost Insights

### Step 17: AI Cost Recommendations

```bash
curl -s $BASE_URL/api/v1/reports/ai/cost-recommendations | jq
```

Expected response:

```json
[
  {
    "application_name": "Payment Gateway",
    "recommendation": "Consider reducing snapshot frequency from 15-minute to 30-minute intervals. Current RPO actual (8 min) is well below target (near-zero). Estimated savings: $45/month.",
    "estimated_savings_monthly": 45.00,
    "risk_level": "low"
  }
]
```

### Step 18: Usage Patterns

```bash
curl -s $BASE_URL/api/v1/reports/ai/usage-patterns | jq
```

### Step 19: Cost Prediction

Forecast costs for the next 12 months:

```bash
curl -s "$BASE_URL/api/v1/reports/ai/cost-prediction?months=12" | jq
```

Expected response:

```json
{
  "current_monthly": 650.00,
  "predicted_monthly_12m": 780.00,
  "growth_rate_pct": 20.0,
  "factors": [
    "Storage growth trend: 50 GB/week",
    "Projected new applications: 2",
    "Snapshot retention expansion"
  ],
  "monthly_forecast": [
    { "month": "2026-03", "predicted_cost": 660.00 },
    { "month": "2026-04", "predicted_cost": 670.00 }
  ]
}
```

## Troubleshooting

**Dashboard shows 0 applications:**
Ensure seed data is loaded (`make seed`) and applications exist.

**Report download returns empty file:**
The mock provider may return minimal PDF content. In production, WeasyPrint generates full PDF reports.

**AI endpoints return generic data:**
Without a real watsonx.ai connection, the mock provider returns template responses. Connect watsonx for real AI analysis.

## Next Steps

Continue to [Tutorial 10: Advanced Protection](10-advanced-protection.md).
