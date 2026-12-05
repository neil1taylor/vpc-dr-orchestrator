# Clone VPC topology and review Terraform executions

Clone the VPC networking of an application to the target region with the DR Orchestrator, review the Terraform it generates, and manage the executions.

By the end of this tutorial you will have:

- The networking of an application cloned to the target region
- A list and detail view of the Terraform executions
- Cloned resources destroyed again

![Clone VPC topology to another region: Source networking is read and Terraform is generated; Terraform executions are listed and viewed; The cloned networking appears in the target region; The cloned resources are destroyed.](images/07-topology-and-terraform.drawio.svg)

[Download the diagram](images/07-topology-and-terraform.drawio.svg) to open and edit it in draw.io. Grey labels are context that already exists; bold labels are what this tutorial sets up or runs.

1. Source networking is read and Terraform is generated.
2. Terraform executions are listed and viewed.
3. The cloned networking appears in the target region.
4. The cloned resources are destroyed.

## Before you begin

- [Create DR applications and assign VPC resources to them](03-applications-and-resources.md) completed (application with assigned resources)
- Shell variables: `BASE_URL`, `APP_ID`

## Terms used in this tutorial

- **Topology cloning**: Reading the source region's networking and generating Terraform that recreates it in the target region.
- **Terraform execution**: One run of the generated Terraform, with its status and output.

## Variable Recap

```bash
export BASE_URL=http://localhost:8080
export APP_ID=$(curl -s $BASE_URL/api/v1/applications | jq -r '.items[] | select(.name == "E-Commerce Platform") | .id')
```

## What Topology Cloning Does

The topology cloner examines the VPC networking configuration in the source region — subnets, security groups, network ACLs, load balancers, VPN gateways — and generates Terraform to replicate that networking in the target region. This ensures the DR environment has identical networking when instances are provisioned during failover.

For **Business** and higher tiers, the networking is pre-provisioned. For **Critical** and **Always On** tiers, the full compute stack is also cloned.

## Step 1: Clone Topology

Generate and execute Terraform for the application's target region:

```bash
curl -s -X POST $BASE_URL/api/v1/applications/$APP_ID/clone-topology | jq
```

Expected response:

```json
{
  "status": "initiated",
  "message": "Topology cloning initiated for E-Commerce Platform",
  "execution_id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  "target_region": "us-east"
}
```

Save the execution ID:

```bash
export EXEC_ID=$(curl -s -X POST $BASE_URL/api/v1/applications/$APP_ID/clone-topology | jq -r '.execution_id')
echo "EXEC_ID=$EXEC_ID"
```

## Step 2: List Terraform Executions

View all Terraform executions for the application:

```bash
curl -s "$BASE_URL/api/v1/terraform/executions?application_id=$APP_ID" | jq
```

Expected response:

```json
{
  "items": [
    {
      "id": "...",
      "application_id": "...",
      "execution_type": "clone_topology",
      "status": "completed",
      "error_message": null,
      "created_at": "2026-02-26T11:00:00Z",
      "updated_at": "2026-02-26T11:02:00Z"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

Possible statuses: `pending`, `planning`, `applying`, `completed`, `failed`, `destroyed`.

## Step 3: View Execution Details

Get the full Terraform plan, state, and outputs:

```bash
curl -s $BASE_URL/api/v1/terraform/executions/$EXEC_ID | jq
```

Expected response:

```json
{
  "id": "...",
  "application_id": "...",
  "execution_type": "clone_topology",
  "status": "completed",
  "plan_json": "{\"resource_changes\": [{\"type\": \"ibm_is_vpc\", \"name\": \"dr-vpc\", \"change\": {\"actions\": [\"create\"]}}]}",
  "state_json": "{\"resources\": [{\"type\": \"ibm_is_vpc\", \"name\": \"dr-vpc\", \"instances\": [{\"attributes\": {\"id\": \"vpc-dr-001\"}}]}]}",
  "output_json": "{\"vpc_id\": \"vpc-dr-001\", \"subnet_ids\": [\"subnet-001\", \"subnet-002\"]}",
  "error_message": null,
  "created_at": "2026-02-26T11:00:00Z",
  "updated_at": "2026-02-26T11:02:00Z"
}
```

Parse the plan to see what resources were created:

```bash
curl -s $BASE_URL/api/v1/terraform/executions/$EXEC_ID | jq '.plan_json | fromjson | .resource_changes[] | {type, name, actions: .change.actions}'
```

Parse the outputs:

```bash
curl -s $BASE_URL/api/v1/terraform/executions/$EXEC_ID | jq '.output_json | fromjson'
```

## Step 4: Destroy Cloned Resources

When you no longer need the cloned topology (e.g., after failback or during testing cleanup):

```bash
curl -s -X POST $BASE_URL/api/v1/terraform/executions/$EXEC_ID/destroy | jq
```

Expected response:

```json
{
  "id": "...",
  "status": "destroyed",
  "message": "Terraform destroy initiated for execution ..."
}
```

## Step 5: Paginate Executions

For applications with many executions:

```bash
curl -s "$BASE_URL/api/v1/terraform/executions?application_id=$APP_ID&page=1&page_size=5" | jq '{total, page, page_size}'
```

### Real IBM Cloud

With a real IBM Cloud account, the topology cloner generates actual Terraform HCL. You can also work with Terraform directly:

```bash
cd terraform/

# Initialize Terraform with IBM Cloud provider
terraform init

# Preview what will be created
terraform plan -var="ibm_cloud_api_key=$IBM_CLOUD_API_KEY" \
               -var="resource_group=my-rg" \
               -var="code_engine_project_name=vpc-dr"

# Apply the configuration
terraform apply -var="ibm_cloud_api_key=$IBM_CLOUD_API_KEY" \
                -var="resource_group=my-rg" \
                -var="code_engine_project_name=vpc-dr"
```

Verify cloned resources:

```bash
ibmcloud is vpcs --output json | jq '.[] | {name, status, resource_group: .resource_group.name}'
ibmcloud is subnets --output json | jq '.[] | {name, vpc: .vpc.name, zone: .zone.name, ipv4_cidr_block}'
```

## Troubleshooting

**"Application not found" on clone-topology:**
Ensure `APP_ID` is set and the application has resources assigned. Topology cloning needs resources to determine what networking to replicate.

**Execution stays in "pending" status:**
In mock mode, executions complete instantly. If stuck, check the backend logs for errors.

**Destroy fails:**
The execution must be in `completed` status to destroy. You cannot destroy a `pending` or `failed` execution.

## Next Steps

Continue to [Tutorial 08: DR Testing](08-dr-testing.md).
