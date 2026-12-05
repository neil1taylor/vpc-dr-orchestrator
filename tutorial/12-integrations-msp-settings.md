# Set up integrations, MSP tenants and settings

Connect Slack, PagerDuty and webhooks to the DR Orchestrator, set notification rules, set up multi-tenant MSP hierarchies, and manage API keys and email.

By the end of this tutorial you will have:

- Slack, PagerDuty and webhook integrations created and tested
- Notification rules in place
- MSP tenants, API keys and email settings configured

![Connect integrations and MSP tenants: Integrations send alerts to Slack, PagerDuty and webhooks; MSP tenants are created; API keys are created.](images/12-integrations-msp-settings.drawio.svg)

[Download the diagram](images/12-integrations-msp-settings.drawio.svg) to open and edit it in draw.io. Grey labels are context that already exists; bold labels are what this tutorial sets up or runs.

1. Integrations send alerts to Slack, PagerDuty and webhooks.
2. MSP tenants are created.
3. API keys are created.

## Before you begin

- [Set up and run the DR Orchestrator on your own computer](01-setup-and-first-run.md) completed (backend running)
- Shell variables: `BASE_URL`, `ACCOUNT_ID`

## Terms used in this tutorial

- **MSP**: Managed service provider: a company that runs DR for several customers (tenants).
- **Webhook**: A URL the DR Orchestrator calls to send an event to another system.

## Variable Recap

```bash
export BASE_URL=http://localhost:8080
export ACCOUNT_ID=$(curl -s $BASE_URL/api/v1/settings/accounts | jq -r '.[0].id')
```

---

## Integrations

Integrations send notifications to external services when DR events occur — failovers, test results, RPO violations, and drift alerts.

### Step 1: Create a Slack Integration

```bash
curl -s -X POST $BASE_URL/api/v1/integrations \
  -H "Content-Type: application/json" \
  -d '{
    "account_id": "'$ACCOUNT_ID'",
    "integration_type": "slack",
    "name": "DR Alerts Channel",
    "config_json": "{\"webhook_url\": \"https://hooks.slack.com/services/T00000000/B00000000/XXXXXXXXXXXXXXXXXXXXXXXX\", \"channel\": \"#dr-alerts\"}"
  }' | jq
```

Expected response:

```json
{
  "id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  "account_id": "...",
  "integration_type": "slack",
  "config_json": "{\"webhook_url\": \"https://hooks.slack.com/services/T00000000/B00000000/XXXXXXXXXXXXXXXXXXXXXXXX\", \"channel\": \"#dr-alerts\"}",
  "status": "active",
  "name": "DR Alerts Channel",
  "created_at": "2026-02-26T14:00:00Z",
  "updated_at": "2026-02-26T14:00:00Z"
}
```

Save the integration ID:

```bash
export SLACK_ID=$(curl -s -X POST $BASE_URL/api/v1/integrations \
  -H "Content-Type: application/json" \
  -d '{
    "account_id": "'$ACCOUNT_ID'",
    "integration_type": "slack",
    "name": "DR Alerts Channel",
    "config_json": "{\"webhook_url\": \"https://hooks.slack.com/services/T00/B00/XXX\", \"channel\": \"#dr-alerts\"}"
  }' | jq -r '.id')
echo "SLACK_ID=$SLACK_ID"
```

### Step 2: Create a PagerDuty Integration

```bash
curl -s -X POST $BASE_URL/api/v1/integrations \
  -H "Content-Type: application/json" \
  -d '{
    "account_id": "'$ACCOUNT_ID'",
    "integration_type": "pagerduty",
    "name": "DR On-Call",
    "config_json": "{\"routing_key\": \"R0XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX\", \"severity_mapping\": {\"critical\": \"critical\", \"warning\": \"warning\"}}"
  }' | jq '{id, integration_type, name, status}'
```

### Step 3: Create a Webhook Integration

```bash
curl -s -X POST $BASE_URL/api/v1/integrations \
  -H "Content-Type: application/json" \
  -d '{
    "account_id": "'$ACCOUNT_ID'",
    "integration_type": "webhook",
    "name": "Custom Webhook",
    "config_json": "{\"url\": \"https://example.com/webhook/dr-events\", \"headers\": {\"Authorization\": \"Bearer token123\"}, \"method\": \"POST\"}"
  }' | jq '{id, integration_type, name, status}'
```

### Step 4: List Integrations

```bash
curl -s "$BASE_URL/api/v1/integrations?account_id=$ACCOUNT_ID" | jq '.[] | {id, integration_type, name, status}'
```

### Step 5: Test an Integration

Verify that the integration can send notifications:

```bash
curl -s -X POST $BASE_URL/api/v1/integrations/$SLACK_ID/test \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Test notification from DR Orchestrator tutorial"
  }' | jq
```

Expected response:

```json
{
  "status": "success",
  "message": "Test notification sent successfully"
}
```

### Step 6: Create Notification Rules

Define which events trigger notifications for each integration:

```bash
curl -s -X POST $BASE_URL/api/v1/integrations/$SLACK_ID/rules \
  -H "Content-Type: application/json" \
  -d '{
    "account_id": "'$ACCOUNT_ID'",
    "event_types_json": "[\"failover_started\", \"failover_completed\", \"rpo_violation\", \"test_failed\"]",
    "severity_filter": "critical",
    "enabled": true
  }' | jq
```

Expected response:

```json
{
  "id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  "account_id": "...",
  "integration_id": "...",
  "event_types_json": "[\"failover_started\", \"failover_completed\", \"rpo_violation\", \"test_failed\"]",
  "severity_filter": "critical",
  "enabled": true,
  "created_at": "2026-02-26T14:10:00Z",
  "updated_at": "2026-02-26T14:10:00Z"
}
```

### Step 7: List Notification Rules

```bash
curl -s $BASE_URL/api/v1/integrations/$SLACK_ID/rules | jq '.[] | {id, severity_filter, enabled}'
```

### Step 8: Delete an Integration

```bash
# Only run if you want to remove
curl -s -X DELETE $BASE_URL/api/v1/integrations/$SLACK_ID -w "\nHTTP Status: %{http_code}\n"
```

Returns HTTP 204 No Content on success.

---

## Multi-Tenant MSP Management

Managed Service Providers (MSPs) can manage multiple customer tenants from a single control plane.

### Step 9: Create an MSP Parent Tenant

```bash
curl -s -X POST $BASE_URL/api/v1/tenants \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Acme Cloud Services",
    "slug": "acme-cloud",
    "tenant_type": "msp_parent",
    "max_applications": 100,
    "max_accounts": 20
  }' | jq
```

Expected response:

```json
{
  "id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  "name": "Acme Cloud Services",
  "slug": "acme-cloud",
  "tenant_type": "msp_parent",
  "parent_id": null,
  "settings_json": "{}",
  "max_applications": 100,
  "max_accounts": 20,
  "status": "active",
  "created_at": "2026-02-26T14:15:00Z",
  "updated_at": "2026-02-26T14:15:00Z"
}
```

Save the parent tenant ID:

```bash
export PARENT_TENANT_ID=$(curl -s -X POST $BASE_URL/api/v1/tenants \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Acme Cloud Services",
    "slug": "acme-cloud",
    "tenant_type": "msp_parent",
    "max_applications": 100,
    "max_accounts": 20
  }' | jq -r '.id')
echo "PARENT_TENANT_ID=$PARENT_TENANT_ID"
```

### Step 10: Create Child Tenants

```bash
curl -s -X POST $BASE_URL/api/v1/tenants \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Customer Alpha Corp",
    "slug": "alpha-corp",
    "tenant_type": "msp_child",
    "parent_id": "'$PARENT_TENANT_ID'",
    "max_applications": 10,
    "max_accounts": 3
  }' | jq '{id, name, tenant_type, parent_id, status}'
```

Create a second child:

```bash
curl -s -X POST $BASE_URL/api/v1/tenants \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Customer Beta Inc",
    "slug": "beta-inc",
    "tenant_type": "msp_child",
    "parent_id": "'$PARENT_TENANT_ID'",
    "max_applications": 25,
    "max_accounts": 5
  }' | jq '{id, name, tenant_type, parent_id, status}'
```

### Step 11: List Tenants

List all tenants:

```bash
curl -s $BASE_URL/api/v1/tenants | jq '.[] | {id, name, tenant_type, status}'
```

List children of a parent:

```bash
curl -s "$BASE_URL/api/v1/tenants?parent_id=$PARENT_TENANT_ID" | jq '.[] | {name, tenant_type, status}'
```

### Step 12: MSP Dashboard

View aggregate statistics across all child tenants:

```bash
curl -s "$BASE_URL/api/v1/tenants/dashboard?parent_tenant_id=$PARENT_TENANT_ID" | jq
```

### Step 13: Compare Tenants

```bash
curl -s "$BASE_URL/api/v1/tenants/dashboard/compare?parent_tenant_id=$PARENT_TENANT_ID" | jq
```

### Step 14: Tenant Stats and Quotas

```bash
export CHILD_TENANT_ID=$(curl -s "$BASE_URL/api/v1/tenants?parent_id=$PARENT_TENANT_ID" | jq -r '.[0].id')

# View stats
curl -s $BASE_URL/api/v1/tenants/$CHILD_TENANT_ID/stats | jq

# Check application quota
curl -s $BASE_URL/api/v1/tenants/$CHILD_TENANT_ID/quota/applications | jq
```

Expected quota response:

```json
{
  "allowed": true,
  "current": 2,
  "limit": 10,
  "reason": null
}
```

### Step 15: Suspend a Tenant

```bash
curl -s -X POST $BASE_URL/api/v1/tenants/$CHILD_TENANT_ID/suspend | jq '{name, status}'
```

Expected response:

```json
{
  "name": "Customer Alpha Corp",
  "status": "suspended"
}
```

---

## API Keys

API keys provide programmatic access to the DR Orchestrator for automation and CI/CD pipelines.

### Step 16: Create an API Key

```bash
curl -s -X POST $BASE_URL/api/v1/api-keys \
  -H "Content-Type: application/json" \
  -d '{
    "tenant_id": "'$PARENT_TENANT_ID'",
    "name": "CI/CD Pipeline Key",
    "scopes": ["read:applications", "write:recovery", "read:reports"]
  }' | jq
```

Expected response:

```json
{
  "id": "...",
  "tenant_id": "...",
  "name": "CI/CD Pipeline Key",
  "key_prefix": "vpc_dr_",
  "scopes": ["read:applications", "write:recovery", "read:reports"],
  "expires_at": null,
  "last_used_at": null,
  "status": "active",
  "created_at": "2026-02-26T14:30:00Z",
  "raw_key": "vpc_dr_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
}
```

> **Important:** The `raw_key` is only shown at creation time. Save it securely — it cannot be retrieved later.

### Step 17: List API Keys

```bash
curl -s "$BASE_URL/api/v1/api-keys?tenant_id=$PARENT_TENANT_ID" | jq '.[] | {id, name, key_prefix, status}'
```

### Step 18: Revoke an API Key

```bash
export KEY_ID=$(curl -s "$BASE_URL/api/v1/api-keys?tenant_id=$PARENT_TENANT_ID" | jq -r '.[0].id')

curl -s -X POST $BASE_URL/api/v1/api-keys/$KEY_ID/revoke | jq
```

Expected response:

```json
{
  "message": "API key revoked successfully"
}
```

---

## Email Notifications

### Step 19: View Notification Settings

```bash
curl -s $BASE_URL/api/v1/settings/notifications/$ACCOUNT_ID | jq
```

### Step 20: Update Notification Settings

```bash
curl -s -X PUT $BASE_URL/api/v1/settings/notifications/$ACCOUNT_ID \
  -H "Content-Type: application/json" \
  -d '{
    "email_enabled": true,
    "recipients": ["ops-team@example.com", "dr-lead@example.com"],
    "digest_frequency": "daily",
    "alert_severities": ["critical", "warning"]
  }' | jq
```

### Step 21: Send a Test Email

```bash
curl -s -X POST $BASE_URL/api/v1/settings/notifications/test \
  -H "Content-Type: application/json" \
  -d '{
    "recipient": "test@example.com"
  }' | jq
```

## Troubleshooting

**Integration test fails:**
In mock mode, integration tests always succeed. In production, ensure the webhook URL, Slack workspace, or PagerDuty routing key is correct.

**Tenant quota exceeded:**
Increase the `max_applications` or `max_accounts` limit via `PATCH /api/v1/tenants/{id}`.

**API key raw_key not shown:**
The raw key is only returned once at creation. If lost, revoke and create a new key.

## Next Steps

Continue to [Tutorial 13: Deploy to IBM Cloud](13-deploy-to-ibm-cloud.md).
