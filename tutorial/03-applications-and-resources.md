# Create DR applications and assign VPC resources to them

Create applications in the DR Orchestrator, pick a protection tier for each, assign discovered VPC resources, and read the confidence score and readiness.

By the end of this tutorial you will have:

- An application with a protection tier
- Resources assigned to that application
- A confidence score and readiness breakdown for it

![Group VPC resources into DR applications: An application is created with a protection tier; Resources are assigned to it; The confidence score and readiness are read.](images/03-applications-and-resources.drawio.svg)

[Download the diagram](images/03-applications-and-resources.drawio.svg) to open and edit it in draw.io. Grey labels are context that already exists; bold labels are what this tutorial sets up or runs.

1. An application is created with a protection tier.
2. Resources are assigned to it.
3. The confidence score and readiness are read.

## Before you begin

- [Connect an IBM Cloud account and discover VPC resources](02-connect-account-and-discover.md) completed (discovery scan run)
- Shell variables: `BASE_URL`, `ACCOUNT_ID`

## Terms used in this tutorial

- **Application**: A group of VPC resources that the DR Orchestrator protects and recovers together.
- **Protection tier**: The level of protection chosen for an application. The tier sets its RPO, RTO and how much infrastructure is pre-provisioned.
- **RPO**: Recovery point objective: how much data, measured in time, you can afford to lose.
- **RTO**: Recovery time objective: how long recovery may take.
- **Confidence score**: The DR Orchestrator's rating of how ready an application is to recover.

## Variable Recap

```bash
export BASE_URL=http://localhost:8080
export ACCOUNT_ID=$(curl -s $BASE_URL/api/v1/settings/accounts | jq -r '.[0].id')
```

## DR Tier Reference

| Tier | User Name | RPO | RTO | Infrastructure |
|------|-----------|-----|-----|----------------|
| `essential` | Essential | 24 h | 4-8 h | None pre-provisioned |
| `business` | Business | 1-4 h | 1-2 h | VPC networking pre-provisioned |
| `critical` | Critical | 15-60 min | 15-30 min | Full stack pre-provisioned (stopped) |
| `always_on` | Always On | Near-zero | Minutes | Fully running standby |

Essential and Business tiers operate agentless. Critical and Always On require DR Agent VSIs (covered in Tutorial 10).

## Step 1: Create an Application

```bash
curl -s -X POST $BASE_URL/api/v1/applications \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Tutorial Web App",
    "description": "Three-tier web application for tutorial walkthrough",
    "tier": "business",
    "source_region": "us-south",
    "target_region": "us-east",
    "account_id": "'$ACCOUNT_ID'"
  }' | jq
```

Expected response:

```json
{
  "id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  "name": "Tutorial Web App",
  "description": "Three-tier web application for tutorial walkthrough",
  "tier": "business",
  "status": "active",
  "source_region": "us-south",
  "target_region": "us-east",
  "account_id": "...",
  "confidence_score": 0
}
```

The confidence score starts at 0 — it increases as you assign resources, configure replication, and run tests.

Save the application ID:

```bash
export NEW_APP_ID=$(curl -s -X POST $BASE_URL/api/v1/applications \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Tutorial Web App",
    "description": "Three-tier web application for tutorial walkthrough",
    "tier": "business",
    "source_region": "us-south",
    "target_region": "us-east",
    "account_id": "'$ACCOUNT_ID'"
  }' | jq -r '.id')
echo "NEW_APP_ID=$NEW_APP_ID"
```

## Step 2: List All Applications

```bash
curl -s $BASE_URL/api/v1/applications | jq '.items[] | {id, name, tier, confidence_score}'
```

Expected response:

```json
{
  "id": "...",
  "name": "E-Commerce Platform",
  "tier": "critical",
  "confidence_score": 85
}
{
  "id": "...",
  "name": "Internal Wiki",
  "tier": "essential",
  "confidence_score": 45
}
{
  "id": "...",
  "name": "Payment Gateway",
  "tier": "always_on",
  "confidence_score": 92
}
{
  "id": "...",
  "name": "Tutorial Web App",
  "tier": "business",
  "confidence_score": 0
}
```

Pagination is supported:

```bash
curl -s "$BASE_URL/api/v1/applications?page=1&page_size=2" | jq '{total, page, page_size}'
```

## Step 3: Find Unassigned Resources

Find VSIs that are not yet assigned to any application:

```bash
curl -s "$BASE_URL/api/v1/resources?account_id=$ACCOUNT_ID&unassigned=true&resource_type=vsi" | jq '.items[] | {id, name, vpc_id}'
```

Save two resource IDs for assignment:

```bash
export RESOURCE_1=$(curl -s "$BASE_URL/api/v1/resources?account_id=$ACCOUNT_ID&unassigned=true&resource_type=vsi" | jq -r '.items[0].id')
export RESOURCE_2=$(curl -s "$BASE_URL/api/v1/resources?account_id=$ACCOUNT_ID&unassigned=true&resource_type=vsi" | jq -r '.items[1].id')
echo "RESOURCE_1=$RESOURCE_1"
echo "RESOURCE_2=$RESOURCE_2"
```

## Step 4: Assign Resources to the Application

```bash
curl -s -X POST $BASE_URL/api/v1/applications/$NEW_APP_ID/resources \
  -H "Content-Type: application/json" \
  -d '{
    "resource_ids": ["'$RESOURCE_1'", "'$RESOURCE_2'"]
  }' | jq
```

Expected response:

```json
[
  {
    "id": "...",
    "crn": "crn:v1:bluemix:public:is:us-south-1:...",
    "name": "web-server-1",
    "resource_type": "vsi",
    "region": "us-south",
    "vpc_id": "...",
    "status": "running",
    "application_id": "...",
    "account_id": "..."
  },
  {
    "id": "...",
    "crn": "crn:v1:bluemix:public:is:us-south-1:...",
    "name": "app-server-1",
    "resource_type": "vsi",
    "region": "us-south",
    "vpc_id": "...",
    "status": "running",
    "application_id": "...",
    "account_id": "..."
  }
]
```

The `application_id` field now shows the app they belong to.

## Step 5: View Application with Confidence Score

```bash
curl -s $BASE_URL/api/v1/applications/$NEW_APP_ID | jq
```

Expected response:

```json
{
  "id": "...",
  "name": "Tutorial Web App",
  "description": "Three-tier web application for tutorial walkthrough",
  "tier": "business",
  "status": "active",
  "source_region": "us-south",
  "target_region": "us-east",
  "account_id": "...",
  "confidence_score": 35
}
```

The confidence score increased after assigning resources. It will continue to increase as you add replication schedules, run tests, and configure alerts.

## Step 6: Check Readiness Breakdown

See exactly what contributes to the confidence score:

```bash
curl -s $BASE_URL/api/v1/reports/readiness/$NEW_APP_ID | jq
```

Expected response:

```json
{
  "total_score": 35,
  "components": {
    "resources": {
      "label": "Resource Assignment",
      "score": 15,
      "max": 20,
      "details": "2 of 3 recommended resources assigned"
    },
    "replication": {
      "label": "Replication Status",
      "score": 0,
      "max": 25,
      "details": "No replication schedule configured"
    },
    "testing": {
      "label": "DR Testing",
      "score": 0,
      "max": 25,
      "details": "No DR tests have been run"
    },
    "topology": {
      "label": "Topology Cloning",
      "score": 20,
      "max": 30,
      "details": "Target region topology partially configured"
    }
  },
  "application_id": "...",
  "application_name": "Tutorial Web App",
  "tier": "business"
}
```

Each component shows its current score, maximum possible score, and a human-readable explanation.

## Step 7: Update an Application

Change the tier from `business` to `critical`:

```bash
curl -s -X PATCH $BASE_URL/api/v1/applications/$NEW_APP_ID \
  -H "Content-Type: application/json" \
  -d '{
    "tier": "critical"
  }' | jq '{name, tier, confidence_score}'
```

Expected response:

```json
{
  "name": "Tutorial Web App",
  "tier": "critical",
  "confidence_score": 35
}
```

You can also update the name, description, or target region:

```bash
curl -s -X PATCH $BASE_URL/api/v1/applications/$NEW_APP_ID \
  -H "Content-Type: application/json" \
  -d '{
    "description": "Upgraded to critical tier for lower RPO/RTO"
  }' | jq '{name, description, tier}'
```

## Step 8: Unassign a Resource

Remove a single resource from the application:

```bash
curl -s -X DELETE $BASE_URL/api/v1/applications/$NEW_APP_ID/resources/$RESOURCE_2 | jq
```

Expected response:

```json
{
  "message": "Resource unassigned successfully"
}
```

## Step 9: Delete an Application

> **Warning:** This deletes the application and unassigns all its resources. Only do this if you want to clean up.

```bash
# Only run this if you want to remove the app
curl -s -X DELETE $BASE_URL/api/v1/applications/$NEW_APP_ID | jq
```

Expected response:

```json
{
  "message": "Application deleted successfully"
}
```

For the rest of the tutorial, we will use the seeded **E-Commerce Platform** application:

```bash
export APP_ID=$(curl -s $BASE_URL/api/v1/applications | jq -r '.items[] | select(.name == "E-Commerce Platform") | .id')
echo "APP_ID=$APP_ID"
```

## Troubleshooting

**"Resource not found" when assigning:**
Ensure the resource IDs come from the same account. Re-run the resource listing with `account_id=$ACCOUNT_ID`.

**Confidence score is 0 after assigning resources:**
The score calculation depends on the mock service implementation. In some cases, scores update after replication and testing are configured.

**Duplicate application name:**
The API allows duplicate names — applications are identified by UUID, not name.

## Next Steps

Continue to [Tutorial 04: Replication and Snapshots](04-replication-and-snapshots.md).
