# Configure and tear down the DR Orchestrator on IBM Cloud

<!-- evidence: none -->

Set the production environment variables, check the production endpoints, open the frontend, monitor and update the deployment, and tear it down. Part 2 of 2.

By the end of this tutorial you will have:

- Production environment variables set
- Verified production endpoints and a reachable frontend
- A way to monitor, update and destroy the deployment

![Configure and tear down the cloud deployment: Production variables are set; The frontend is reachable; The deployment is monitored, updated, then torn down.](images/13-deploy-to-ibm-cloud-part-2.drawio.svg)

[Download the diagram](images/13-deploy-to-ibm-cloud-part-2.drawio.svg) to open and edit it in draw.io. Grey labels are context that already exists; bold labels are what this tutorial sets up or runs.

1. Production variables are set.
2. The frontend is reachable.
3. The deployment is monitored, updated, then torn down.

## Before you begin

- [Deploy the DR Orchestrator to IBM Cloud with Terraform](13-deploy-to-ibm-cloud.md) (part 1) completed: the Code Engine apps run and migrations are applied
- Run the commands from the `terraform` directory where you ran `terraform apply`

## Terms used in this tutorial

- **Code Engine**: IBM Cloud service that runs containers without you managing servers.
- **Terraform**: A tool that creates cloud resources from configuration files.

## Step 1: Load Seed Data (Optional)

```bash
cd ../backend
DATABASE_URL=$DATABASE_URL python -m scripts.seed
cd ../terraform
```

## Step 2: Configure Production Environment Variables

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

## Step 3: Verify Production Endpoints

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

## Step 4: Access the Frontend

Open the frontend URL in a browser:

```bash
echo "Open in browser: $FRONTEND_URL"
```

Or verify it's running:

```bash
curl -s -o /dev/null -w "HTTP Status: %{http_code}\n" $FRONTEND_URL
```

## Step 5: Monitor the Deployment

```bash
# View application logs
ibmcloud ce app logs --name vpc-dr-backend --follow

# View application instances
ibmcloud ce app get --name vpc-dr-backend

# View revisions
ibmcloud ce revision list --app vpc-dr-backend
```

## Step 6: Update the Deployment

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

## Step 7: Teardown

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
