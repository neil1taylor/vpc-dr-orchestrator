# Deploy the DR Orchestrator to IBM Cloud with Terraform

Build the DR Orchestrator images, push them to IBM Container Registry, deploy to IBM Cloud Code Engine with Terraform, and verify the production setup.

By the end of this tutorial you will have:

- Images in IBM Container Registry
- The DR Orchestrator running on IBM Cloud Code Engine
- A verified deployment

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

## Step 8: Load Seed Data (Optional)

```bash
cd ../backend
DATABASE_URL=$DATABASE_URL python -m scripts.seed
cd ../terraform
```

## Step 9: Configure Production Environment Variables

The following environment variables must be set in the Code Engine application (via secrets or environment configuration):

| Variable | Value | Description |
|----------|-------|-------------|
| `APP_ENV` | `production` | Enables production mode |
| `USE_MOCK_PROVIDER` | `false` | Use real IBM Cloud APIs |
| `SECRET_KEY` | (generate) | `python -c "import secrets; print(secrets.token_urlsafe(32))"` |
| `IBM_CLOUD_API_KEY` | (from IAM) | Service ID API key |
| `IBM_CLOUD_REGION` | `us-south` | Primary region |
| `DATABASE_URL` | (from Terraform output) | PostgreSQL connection string |
| `COS_ENDPOINT` | `s3.us-south.cloud-object-storage.appdomain.cloud` | COS endpoint |
| `COS_BUCKET` | `vpc-dr-artifacts-us-south` | COS bucket name |
| `COS_API_KEY` | (from IAM) | COS access key |
| `CORS_ORIGINS` | `["https://<frontend-url>"]` | Frontend Code Engine URL |
| `SMTP_HOST` | (your SMTP server) | Email notifications |
| `SMTP_PORT` | `587` | SMTP port |
| `SMTP_USERNAME` | (your SMTP user) | SMTP authentication |
| `SMTP_PASSWORD` | (your SMTP password) | SMTP authentication |
| `WATSONX_PROJECT_ID` | (from watsonx.ai) | AI features |
| `WATSONX_URL` | `https://us-south.ml.cloud.ibm.com` | watsonx.ai endpoint |

Update the Code Engine backend app:

```bash
ibmcloud ce app update --name vpc-dr-backend \
  --env APP_ENV=production \
  --env USE_MOCK_PROVIDER=false \
  --env IBM_CLOUD_REGION=us-south \
  --env CORS_ORIGINS='["'$FRONTEND_URL'"]'
```

## Step 10: Verify Production Endpoints

Run the same tutorial commands against the production URL:

```bash
export BASE_URL=$BACKEND_URL

# Health
curl -s $BASE_URL/api/v1/health | jq

# Regions
curl -s $BASE_URL/api/v1/settings/regions | jq

# Dashboard
curl -s $BASE_URL/api/v1/reports/dashboard | jq
```

## Step 11: Access the Frontend

Open the frontend URL in a browser:

```bash
echo "Open in browser: $FRONTEND_URL"
```

Or verify it's running:

```bash
curl -s -o /dev/null -w "HTTP Status: %{http_code}\n" $FRONTEND_URL
```

## Step 12: Monitor the Deployment

```bash
# View application logs
ibmcloud ce app logs --name vpc-dr-backend --follow

# View application instances
ibmcloud ce app get --name vpc-dr-backend

# View revisions
ibmcloud ce revision list --app vpc-dr-backend
```

## Step 13: Update the Deployment

After code changes, rebuild and push:

```bash
# Rebuild
make build

# Re-tag and push
podman tag vpc_dr_backend:latest icr.io/vpc-dr/backend:latest
podman push icr.io/vpc-dr/backend:latest

# Force Code Engine to pull new image
ibmcloud ce app update --name vpc-dr-backend --image icr.io/vpc-dr/backend:latest
```

## Step 14: Teardown

To destroy all IBM Cloud resources:

```bash
cd terraform/
terraform destroy
```

Type `yes` when prompted. This removes:
- Code Engine project and all applications
- PostgreSQL database (data is permanently deleted)
- COS instance and bucket
- IAM service ID and policies
- Secrets

> **Warning:** `terraform destroy` is irreversible. All data in PostgreSQL and COS will be permanently deleted.

Clean up the container registry:

```bash
ibmcloud cr image-rm icr.io/vpc-dr/backend:latest
ibmcloud cr image-rm icr.io/vpc-dr/frontend:latest
ibmcloud cr namespace-rm vpc-dr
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

**Frontend cannot reach backend:**
Ensure `CORS_ORIGINS` includes the frontend URL. Update with `ibmcloud ce app update`.

**"Unauthorized" errors in production:**
Verify the `IBM_CLOUD_API_KEY` is set and the service ID has the required IAM policies (VPC Viewer/Operator, COS Reader/Writer, DNS Manager).

## Summary

You have completed the full tutorial series. You now know how to:

- Set up a local development environment (Tutorial 01)
- Discover and inventory VPC resources (Tutorial 02)
- Define DR applications with protection tiers (Tutorial 03)
- Configure replication and snapshots (Tutorial 04)
- Execute failover and failback workflows (Tutorials 05-06)
- Clone VPC topology with Terraform (Tutorial 07)
- Run sandbox DR tests (Tutorial 08)
- Generate reports and cost analysis (Tutorial 09)
- Manage standby infrastructure and continuous replication (Tutorial 10)
- Configure runbooks, drift detection, and alerts (Tutorial 11)
- Set up integrations, multi-tenancy, and API keys (Tutorial 12)
- Deploy to IBM Cloud with Terraform (Tutorial 13)

Return to the [Tutorial Index](README.md) for quick reference.
