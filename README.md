# IBM Cloud DR Orchestrator

A SaaS disaster recovery orchestration platform for IBM Cloud VPC environments.

## Quick Start

### Prerequisites

- Python 3.12+
- Node.js 20+
- Docker & Docker Compose

### Setup

```bash
# Copy environment variables
cp .env.example .env

# Start PostgreSQL
make dev-db

# Backend
cd backend && pip install -e ".[dev]"
make dev-backend

# Frontend
cd frontend && npm install
make dev-frontend
```

### Development

| Command | Action |
|---------|--------|
| `make dev-db` | Start PostgreSQL in Docker |
| `make dev-backend` | Start FastAPI on :8080 |
| `make dev-frontend` | Start Vite dev server on :5173 |
| `make dev-all` | Start everything via Docker Compose |
| `make test` | Run all tests |
| `make lint` | Lint everything |
| `make format` | Format everything |
| `make migrate` | Run database migrations |

## Architecture

- **Backend:** Python / FastAPI, deployed to IBM Cloud Code Engine
- **Frontend:** React / Vite / IBM Carbon Design System, deployed to Code Engine
- **Database:** PostgreSQL (IBM Cloud Databases)
- **Infrastructure:** Terraform

See [PRD.md](PRD.md) for full product requirements.
