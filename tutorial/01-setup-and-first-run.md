# Set up and run the DR Orchestrator on your own computer

<!-- evidence: none -->

Clone the DR Orchestrator, start its database, load seed data and start the backend on your own computer. This is part 1 of 2; part 2 verifies the API.

By the end of part 1 you will have:

- The DR Orchestrator backend running on your computer with seed data loaded

![Set up the DR Orchestrator on your computer: The repository is cloned and .env is configured; PostgreSQL runs and holds the vpc_dr database; The backend starts in mock mode on port 8080; The seed data is loaded into the database.](images/01-setup-and-first-run.drawio.svg)

[Download the diagram](images/01-setup-and-first-run.drawio.svg) to open and edit it in draw.io. Grey labels are context that already exists; bold labels are what this tutorial sets up or runs.

1. The repository is cloned and .env is configured.
2. PostgreSQL runs and holds the vpc_dr database.
3. The backend starts in mock mode on port 8080.
4. The seed data is loaded into the database.

## Before you begin

- Python 3.12+, Node.js 20+, Docker or Podman, curl, jq, make (see [README](README.md))

## Terms used in this tutorial

- **Mock mode**: The backend returns built-in sample VPC data instead of calling IBM Cloud, so no account is needed.
- **Seed data**: Sample applications and resources the backend loads into its database so the later pages have something to work on.

## Step 1: Clone the Repository

```bash
git clone https://github.com/neil1taylor/vpc-dr-orchestrator.git vpc_dr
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

Continue to [Set up and run the DR Orchestrator, part 2: verify the API](01-setup-and-first-run-part-2.md).
