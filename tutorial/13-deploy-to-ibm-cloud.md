# Deploy the DR Orchestrator to IBM Cloud with Terraform

<!-- evidence: none -->

Build the DR Orchestrator images, push them to IBM Container Registry, deploy to IBM Cloud Code Engine with Terraform and run migrations. Part 1 of 2.

By the end of part 1 you will have:

- Images in IBM Container Registry
- The DR Orchestrator running on IBM Cloud Code Engine
- A verified deployment with database migrations applied

![Deploy the DR Orchestrator to IBM Cloud: The Docker images are built; The images are pushed to IBM Container Registry; Terraform runs from your computer; Terraform deploys the Code Engine applications; PostgreSQL is provisioned and migrations run.](images/13-deploy-to-ibm-cloud.drawio.svg)

[Download the diagram](images/13-deploy-to-ibm-cloud.drawio.svg) to open and edit it in draw.io. Grey labels are context that already exists; bold labels are what this tutorial sets up or runs.

1. The Docker images are built.
2. The images are pushed to IBM Container Registry.
3. Terraform runs from your computer.
4. Terraform deploys the Code Engine applications.
5. PostgreSQL is provisioned and migrations run.

## Before you begin

- All prior tutorials completed (or at minimum, Tutorial 01)
- IBM Cloud account with pay-as-you-go billing
- Tools: `ibmcloud` CLI, `terraform` 1.5+, `podman` or `docker`
- IBM Cloud CLI plugins: `code-engine`, `container-registry`, `vpc-infrastructure`

Install the required CLI plugins:

```bash
ibmcloud plugin install code-engine
ibmcloud plugin install container-registry
ibmcloud plugin install vpc-infrastructure
```

## Terms used in this tutorial

- **Code Engine**: IBM Cloud service that runs containers without you managing servers.
- **Container Registry**: IBM Cloud service that stores container images.
- **Terraform**: A tool that creates cloud resources from configuration files.

## Step 1: Authenticate with IBM Cloud

```bash
ibmcloud login --sso
ibmcloud target -r us-south -g default
```

Replace `default` with your resource group name.

## Step 2: Build Docker Images

```bash
make build
```

This runs `podman-compose build backend frontend`, producing:
- `vpc_dr_backend:latest` — FastAPI backend
- `vpc_dr_frontend:latest` — Vite/React frontend

## Step 3: Push to IBM Container Registry

Create a namespace and push images:

```bash
# Create namespace
ibmcloud cr namespace-add vpc-dr

# Log in to container registry
ibmcloud cr login

# Tag images
podman tag vpc_dr_backend:latest icr.io/vpc-dr/backend:latest
podman tag vpc_dr_frontend:latest icr.io/vpc-dr/frontend:latest

# Push images
podman push icr.io/vpc-dr/backend:latest
podman push icr.io/vpc-dr/frontend:latest
```

Verify:

```bash
ibmcloud cr image-list --restrict vpc-dr
```

## Step 4: Configure Terraform Variables

```bash
cd terraform/
```

Create a `terraform.tfvars` file:

```bash
cat > terraform.tfvars << 'EOF'
ibm_cloud_api_key      = "YOUR_API_KEY_HERE"
region                 = "us-south"
resource_group         = "default"
project_prefix         = "vpc-dr"
code_engine_project_name = "vpc-dr-prod"
EOF
```

> **Security:** Never commit `terraform.tfvars` to version control. It contains your API key.

## Step 5: Deploy with Terraform

```bash
# Initialize Terraform and download the IBM Cloud provider
terraform init

# Preview resources to be created
terraform plan
```

Review the plan output. Terraform will create:

| Resource | Type | Details |
|----------|------|---------|
| Code Engine project | `ibm_code_engine_project` | Serverless container platform |
| Backend app | `ibm_code_engine_app` | 1 CPU, 4 GB RAM, scales 1-5 |
| Frontend app | `ibm_code_engine_app` | 0.5 CPU, 2 GB RAM, scales 1-3 |
| PostgreSQL | `ibm_database` | Standard plan, private endpoint, auto-scaling |
| COS instance | `ibm_resource_instance` | Standard plan, global |
| COS bucket | `ibm_cos_bucket` | Smart tier, versioned, 7-day multipart expiry |
| Service ID | `ibm_iam_service_id` | Backend service identity |
| IAM policies | `ibm_iam_service_policy` | VPC, COS, DB, CE, DNS access |
| Secrets | `ibm_code_engine_secret` | DB credentials, API key |

Apply:

```bash
terraform apply
```

Type `yes` when prompted. Deployment takes approximately 15-30 minutes (PostgreSQL provisioning is the bottleneck).

## Step 6: Verify Deployment

Get the deployed URLs:

```bash
export BACKEND_URL=$(terraform output -raw backend_url)
export FRONTEND_URL=$(terraform output -raw frontend_url)

echo "Backend:  $BACKEND_URL"
echo "Frontend: $FRONTEND_URL"
```

Test the health check:

```bash
curl -s $BACKEND_URL/api/v1/health | jq
```

Expected response:

```json
{
  "status": "healthy",
  "service": "vpc-dr-orchestrator",
  "version": "0.1.0"
}
```

Verify Code Engine applications:

```bash
ibmcloud ce project select --name vpc-dr-prod
ibmcloud ce app list
```

## Step 7: Run Database Migrations

Get the database connection string and run migrations:

```bash
export DATABASE_URL=$(terraform output -raw database_connection_string)

cd ../backend
DATABASE_URL=$DATABASE_URL alembic upgrade head
cd ../terraform
```

## Troubleshooting

**Terraform init fails:**
Ensure `terraform` 1.5+ is installed and you have internet access to download the IBM Cloud provider.

**PostgreSQL provisioning takes too long:**
IBM Cloud managed databases can take 15-30 minutes to provision. This is normal.

**Code Engine app shows "failed":**
Check the application logs: `ibmcloud ce app logs --name vpc-dr-backend`. Common issues:
- Database connection refused (private endpoint not yet ready)
- Missing environment variables
- Image pull failure (check registry permissions)

## Next Steps

Continue to [Deploy the DR Orchestrator to IBM Cloud, part 2: configure and tear down](13-deploy-to-ibm-cloud-part-2.md).
