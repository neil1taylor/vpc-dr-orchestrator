# Set up and run the DR Orchestrator on your own computer

Clone the DR Orchestrator, start its database and backend with mock data, and confirm with the health check that the API answers on your own computer.

By the end of this tutorial you will have:

- The DR Orchestrator backend running on your computer with seed data loaded
- A health check that returns a healthy status

## Before you begin

- Python 3.12+, Node.js 20+, Docker or Podman, curl, jq, make (see [README](README.md))

## Terms used in this tutorial

- **Mock mode**: The backend returns built-in sample VPC data instead of calling IBM Cloud, so no account is needed.
- **Seed data**: Sample applications and resources the backend loads into its database so the later pages have something to work on.

## Step 1: Clone the Repository

```bash
git clone <repo-url> vpc_dr
cd vpc_dr
```

## Step 2: Configure Environment Variables

```bash
cp .env.example .env
```

Open `.env` and review the defaults:

```dotenv
# Database
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/vpc_dr
DATABASE_URL_SYNC=postgresql://postgres:postgres@localhost:5432/vpc_dr

# Backend
APP_ENV=development
SECRET_KEY=change-me-in-production
CORS_ORIGINS=["http://localhost:5173"]

# IBM Cloud (leave blank for mock mode)
IBM_CLOUD_API_KEY=
IBM_CLOUD_REGION=us-south

# watsonx.ai (leave blank for mock mode)
WATSONX_PROJECT_ID=
WATSONX_URL=https://us-south.ml.cloud.ibm.com

# Cloud Object Storage (leave blank for mock mode)
COS_ENDPOINT=
COS_BUCKET=
COS_API_KEY=
```

For mock mode (the default), you do not need to change anything.

## Step 3: Start PostgreSQL

```bash
make dev-db
```

This runs `podman-compose up -d postgres` (or `docker-compose`), starting a PostgreSQL 16 container on port 5432 with:
- User: `postgres`
- Password: `postgres`
- Database: `vpc_dr`

Verify the database is running:

```bash
podman-compose ps
```

## Step 4: Install Backend Dependencies

```bash
cd backend
pip install -e ".[dev]"
cd ..
```

This installs FastAPI, SQLAlchemy, Alembic, pytest, ruff, and all other dependencies from `backend/pyproject.toml`.

## Step 5: Run Database Migrations

```bash
make migrate
```

This runs `alembic upgrade head` to create all tables.

## Step 6: Load Seed Data

```bash
make seed
```

This runs `backend/scripts/seed.py`, which creates:

| Item | Details |
|------|---------|
| Account connection | IBM Cloud account ID `a1b2c3d4e5f6`, name "Demo Account" |
| E-Commerce Platform | Tier: critical, us-south → us-east, confidence: 85% |
| Internal Wiki | Tier: essential, us-south → eu-gb, confidence: 45% |
| Payment Gateway | Tier: always_on, us-south → us-east, confidence: 92% |

## Step 7: Start the Backend

```bash
make dev-backend
```

This runs `uvicorn app.main:app --reload --host 0.0.0.0 --port 8080`.

## Step 8: Start the Frontend (Optional)

In a separate terminal:

```bash
make dev-frontend
```

This starts the Vite dev server on port 5173. The frontend is not required for the CLI tutorial, but you can open `http://localhost:5173` to see the UI.

## Step 9: Alternative: Start Everything at Once

Instead of steps 3-8, you can run:

```bash
make dev-all
```

This starts PostgreSQL, backend, and frontend via Docker Compose. You still need to run migrations and seed data separately:

```bash
make migrate
make seed
```

## Step 10: Set the Base URL

All tutorials use this variable:

```bash
export BASE_URL=http://localhost:8080
```

## Step 11: Verify Health Check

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

## Step 12: Verify Readiness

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

## Step 13: Verify Seed Data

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

## Troubleshooting

**Port 5432 already in use:**
Another PostgreSQL instance is running. Stop it or change the port in `docker-compose.yml`.

**Port 8080 already in use:**
Another service is using 8080. Kill it with `lsof -ti:8080 | xargs kill` or change the backend port.

**Database connection refused:**
Wait a few seconds after `make dev-db` for PostgreSQL to finish starting. Check with `podman-compose logs postgres`.

**Python module not found:**
Ensure you installed with `pip install -e ".[dev]"` from the `backend/` directory and your virtual environment is activated.

**Migrations fail:**
Ensure the database is running and `DATABASE_URL` in `.env` matches the PostgreSQL container settings.

## Next Steps

Continue to [Tutorial 02: Connect Account and Discover](02-connect-account-and-discover.md).
