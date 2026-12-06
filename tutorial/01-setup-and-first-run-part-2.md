# Verify the DR Orchestrator API on your own computer (part 2)

<!-- evidence: none -->

Start the frontend, set the base URL and confirm with the health check, readiness check and seed data that the DR Orchestrator API answers. This is part 2 of 2.

By the end of this tutorial you will have:

- A health check that returns a healthy status
- A readiness check that shows the mock provider
- Seed data that you can list

![Verify the DR Orchestrator API on your computer: The health and readiness checks respond; The seed data lists through the API.](images/01-setup-and-first-run-part-2.drawio.svg)

[Download the diagram](images/01-setup-and-first-run-part-2.drawio.svg) to open and edit it in draw.io. Grey labels are context that already exists; bold labels are what this tutorial sets up or runs.

1. The health and readiness checks respond.
2. The seed data lists through the API.

## Before you begin

- [Set up and run the DR Orchestrator on your own computer](01-setup-and-first-run.md) (part 1) completed: the database and backend are running and seed data is loaded

## Terms used in this tutorial

- **Mock mode**: The backend returns built-in sample VPC data instead of calling IBM Cloud, so no account is needed.
- **Seed data**: Sample applications and resources the backend loads into its database so the later pages have something to work on.

## Step 1: Start the Frontend (Optional)

In a separate terminal:

```bash
make dev-frontend
```

This starts the Vite dev server on port 5173. The frontend is not required for the CLI tutorial, but you can open `http://localhost:5173` to see the UI.

## Step 2: Alternative: Start Everything at Once

Instead of starting the database, backend and frontend one by one (steps 3 and 7 of part 1 and step 1 of this part), you can run:

```bash
make dev-all
```

This starts PostgreSQL, backend, and frontend via Docker Compose. You still need to run migrations and seed data separately:

```bash
make migrate
make seed
```

## Step 3: Set the Base URL

All tutorials use this variable:

```bash
export BASE_URL=http://localhost:8080
```

## Step 4: Verify Health Check

```bash
curl -s $BASE_URL/api/v1/health | jq
```

Expected response:

```json
{
  "status": "healthy",
  "service": "vpc-dr-orchestrator",
  "version": "0.1.0"
}
```

## Step 5: Verify Readiness

```bash
curl -s $BASE_URL/api/v1/readiness | jq
```

Expected response:

```json
{
  "status": "ready",
  "database": "connected",
  "provider": "mock"
}
```

The `"provider": "mock"` confirms the mock provider is active.

## Step 6: Verify Seed Data

List connected accounts:

```bash
curl -s $BASE_URL/api/v1/settings/accounts | jq
```

Expected response:

```json
[
  {
    "id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
    "name": "Demo Account",
    "ibm_cloud_account_id": "a1b2c3d4e5f6",
    "status": "connected"
  }
]
```

Save the account connection ID for later tutorials:

```bash
export ACCOUNT_ID=$(curl -s $BASE_URL/api/v1/settings/accounts | jq -r '.[0].id')
echo "ACCOUNT_ID=$ACCOUNT_ID"
```

List seeded applications:

```bash
curl -s $BASE_URL/api/v1/applications | jq
```

Expected response:

```json
{
  "items": [
    {
      "id": "...",
      "name": "E-Commerce Platform",
      "tier": "critical",
      "status": "active",
      "source_region": "us-south",
      "target_region": "us-east",
      "confidence_score": 85
    },
    {
      "id": "...",
      "name": "Internal Wiki",
      "tier": "essential",
      "status": "active",
      "source_region": "us-south",
      "target_region": "eu-gb",
      "confidence_score": 45
    },
    {
      "id": "...",
      "name": "Payment Gateway",
      "tier": "always_on",
      "status": "active",
      "source_region": "us-south",
      "target_region": "us-east",
      "confidence_score": 92
    }
  ],
  "total": 3,
  "page": 1,
  "page_size": 20
}
```

Save the first application ID:

```bash
export APP_ID=$(curl -s $BASE_URL/api/v1/applications | jq -r '.items[0].id')
echo "APP_ID=$APP_ID"
```

## Clean up

Tutorials 02 to 12 create records in the local database. To stop and keep your data, press Ctrl+C in the terminal that runs `make dev-backend`, then run `podman-compose stop postgres`. To remove the database and all records, run `podman-compose down -v` from the repository folder. The `-v` option deletes the `pgdata` volume that holds the data. `make dev-db` and `make seed` recreate it.

## Next Steps

Continue to [Tutorial 02: Connect Account and Discover](02-connect-account-and-discover.md).
