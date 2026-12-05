# Connect an IBM Cloud account and discover VPC resources

Connect an IBM Cloud account to the DR Orchestrator, run a discovery scan of its VPC resources, review what it finds, and use the suggested groupings.

By the end of this tutorial you will have:

- An account connected to the DR Orchestrator
- A completed discovery scan with its resources listed
- The AI grouping suggestions for those resources

![Discover VPC resources with the DR Orchestrator: An account is connected; A discovery scan runs; The scan lists the account's resources; The AI suggests groups for the resources.](images/02-connect-account-and-discover.drawio.svg)

[Download the diagram](images/02-connect-account-and-discover.drawio.svg) to open and edit it in draw.io. Grey labels are context that already exists; bold labels are what this tutorial sets up or runs.

1. An account is connected.
2. A discovery scan runs.
3. The scan lists the account's resources.
4. The AI suggests groups for the resources.

## Before you begin

- [Set up and run the DR Orchestrator on your own computer](01-setup-and-first-run.md) and [part 2](01-setup-and-first-run-part-2.md) completed (backend running, seed data loaded)
- Shell variables: `BASE_URL`, `ACCOUNT_ID`

## Terms used in this tutorial

- **Discovery scan**: A job that reads the VPC resources in an account so the DR Orchestrator can list them.
- **Resource**: One item found by a scan, such as a virtual server instance (VSI) or a volume.

## Variable Recap

```bash
export BASE_URL=http://localhost:8080
export ACCOUNT_ID=$(curl -s $BASE_URL/api/v1/settings/accounts | jq -r '.[0].id')
```

## Step 1: List Available Regions

```bash
curl -s $BASE_URL/api/v1/settings/regions | jq
```

Expected response:

```json
[
  { "name": "us-south", "display_name": "Dallas", "status": "available" },
  { "name": "us-east", "display_name": "Washington DC", "status": "available" },
  { "name": "eu-gb", "display_name": "London", "status": "available" },
  { "name": "eu-de", "display_name": "Frankfurt", "status": "available" },
  { "name": "jp-tok", "display_name": "Tokyo", "status": "available" },
  { "name": "au-syd", "display_name": "Sydney", "status": "available" }
]
```

Six IBM Cloud MZR (Multi-Zone Region) endpoints are supported.

## Step 2: Connect a New Account

The seed data already created a "Demo Account". To connect a second account:

```bash
curl -s -X POST $BASE_URL/api/v1/settings/accounts \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Tutorial Account",
    "ibm_cloud_account_id": "tutorial-acct-001",
    "api_key": "mock-api-key-for-tutorial"
  }' | jq
```

Expected response:

```json
{
  "id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  "name": "Tutorial Account",
  "ibm_cloud_account_id": "tutorial-acct-001",
  "status": "connected"
}
```

Save the new account ID:

```bash
export TUTORIAL_ACCOUNT_ID=$(curl -s -X POST $BASE_URL/api/v1/settings/accounts \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Tutorial Account",
    "ibm_cloud_account_id": "tutorial-acct-001",
    "api_key": "mock-api-key-for-tutorial"
  }' | jq -r '.id')
echo "TUTORIAL_ACCOUNT_ID=$TUTORIAL_ACCOUNT_ID"
```

> **Note:** If you already ran the account-creation command, use `ACCOUNT_ID` from the seed data instead to avoid creating duplicate accounts.

### Real IBM Cloud

To connect a real IBM Cloud account, first create an API key:

```bash
ibmcloud login --sso
ibmcloud iam api-key-create dr-orchestrator-key -d "DR Orchestrator service key" --file apikey.json
```

Then use the real API key:

```bash
curl -s -X POST $BASE_URL/api/v1/settings/accounts \
  -H "Content-Type: application/json" \
  -d '{
    "name": "My IBM Cloud Account",
    "ibm_cloud_account_id": "'$(ibmcloud account show --output json | jq -r '.account_id')'",
    "api_key": "'$(jq -r '.apikey' apikey.json)'"
  }' | jq
```

## Step 3: Start a Discovery Scan

Scan the us-south region for VPC resources:

```bash
curl -s -X POST $BASE_URL/api/v1/discovery/scan \
  -H "Content-Type: application/json" \
  -d '{
    "account_id": "'$ACCOUNT_ID'",
    "region": "us-south"
  }' | jq
```

Expected response:

```json
{
  "scan_id": "scan-xxxxxxxx",
  "status": "completed",
  "account_id": "...",
  "resources_found": 42,
  "resources": [
    {
      "id": "...",
      "crn": "crn:v1:bluemix:public:is:us-south:...",
      "name": "prod-vpc",
      "resource_type": "vpc",
      "region": "us-south",
      "vpc_id": "...",
      "status": "available",
      "application_id": null,
      "account_id": "..."
    }
  ]
}
```

Save the scan ID:

```bash
export SCAN_ID=$(curl -s -X POST $BASE_URL/api/v1/discovery/scan \
  -H "Content-Type: application/json" \
  -d '{
    "account_id": "'$ACCOUNT_ID'",
    "region": "us-south"
  }' | jq -r '.scan_id')
echo "SCAN_ID=$SCAN_ID"
```

In mock mode the scan completes instantly and returns resources including:
- **VPCs:** prod-vpc, staging-vpc, dev-vpc
- **VSIs:** web-server, app-server, api-server, db-primary, db-replica, cache-server, worker, bastion
- **Volumes:** Boot volumes (100 GB each), data volumes (250-2000 GB)
- **Networking:** Subnets, security groups, ACLs, load balancers, VPN gateways, floating IPs

## Step 4: Check Scan Status

For long-running scans (real IBM Cloud), poll the status:

```bash
curl -s $BASE_URL/api/v1/discovery/scan/$SCAN_ID | jq '{scan_id, status, resources_found}'
```

Expected response:

```json
{
  "scan_id": "scan-xxxxxxxx",
  "status": "completed",
  "resources_found": 42
}
```

Possible statuses: `pending`, `running`, `completed`, `failed`.

## Step 5: Get AI Grouping Suggestions

The AI grouping endpoint analyzes discovered resources and suggests logical application groupings:

```bash
curl -s -X POST "$BASE_URL/api/v1/discovery/suggest-groupings?account_id=$ACCOUNT_ID&region=us-south" | jq
```

Expected response:

```json
[
  {
    "group_name": "Production Web Stack",
    "resources": ["web-server-1", "app-server-1", "db-primary"],
    "suggested_tier": "critical",
    "reasoning": "Frontend and backend servers with primary database form a critical production workload"
  },
  {
    "group_name": "Staging Environment",
    "resources": ["staging-web", "staging-app"],
    "suggested_tier": "essential",
    "reasoning": "Non-production staging servers with lower protection requirements"
  }
]
```

These suggestions help you decide which resources to group into DR applications (covered in Tutorial 03).

## Step 6: Browse Discovered Resources

List all discovered resources:

```bash
curl -s "$BASE_URL/api/v1/resources?account_id=$ACCOUNT_ID" | jq
```

Filter by resource type:

```bash
# VSIs only
curl -s "$BASE_URL/api/v1/resources?account_id=$ACCOUNT_ID&resource_type=vsi" | jq '.items[] | {name, status, vpc_id}'

# Volumes only
curl -s "$BASE_URL/api/v1/resources?account_id=$ACCOUNT_ID&resource_type=volume" | jq '.items[] | {name, status}'
```

Filter unassigned resources (not yet assigned to any application):

```bash
curl -s "$BASE_URL/api/v1/resources?account_id=$ACCOUNT_ID&unassigned=true" | jq '.total'
```

Filter by VPC:

```bash
curl -s "$BASE_URL/api/v1/resources?account_id=$ACCOUNT_ID&region=us-south" | jq '.items[] | select(.name | test("prod")) | {name, resource_type}'
```

Paginate through results:

```bash
curl -s "$BASE_URL/api/v1/resources?account_id=$ACCOUNT_ID&page=1&page_size=5" | jq '{total, page, page_size, count: (.items | length)}'
```

## Step 7: Get a Single Resource

```bash
export RESOURCE_ID=$(curl -s "$BASE_URL/api/v1/resources?account_id=$ACCOUNT_ID&resource_type=vsi" | jq -r '.items[0].id')
curl -s $BASE_URL/api/v1/resources/$RESOURCE_ID | jq
```

Expected response:

```json
{
  "id": "...",
  "crn": "crn:v1:bluemix:public:is:us-south-1:...:instance:...",
  "name": "web-server-1",
  "resource_type": "vsi",
  "region": "us-south",
  "vpc_id": "...",
  "status": "running",
  "application_id": null,
  "account_id": "..."
}
```

### Real IBM Cloud

Verify discovered resources against the IBM Cloud CLI:

```bash
ibmcloud is vpcs --output json | jq '.[].name'
ibmcloud is instances --output json | jq '.[] | {name, status, vpc: .vpc.name}'
```

## Troubleshooting

**Scan returns 0 resources:**
Ensure `USE_MOCK_PROVIDER=true` (the default) is set in `.env`. With mock mode on, every scan returns deterministic data.

**Account not found:**
Re-run `export ACCOUNT_ID=...` from Tutorial 01 part 2, step 6. Account IDs are UUIDs, not the IBM Cloud account string.

**AI grouping returns empty:**
This requires discovered resources in the database. Run a scan first (step 3).

## Next Steps

Continue to [Tutorial 03: Applications and Resources](03-applications-and-resources.md).
