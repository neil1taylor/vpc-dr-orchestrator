# IBM Cloud DR Orchestrator for VPC disaster recovery

A disaster recovery orchestration platform that protects IBM Cloud VPC applications with snapshots, cross-region copies and a guided failover.

![How the DR Orchestrator protects a VPC: The backend runs on IBM Cloud Code Engine; PostgreSQL stores state; Snapshots and replication protect VPC resources.](tutorial/images/overview.drawio.svg)

[Download the diagram](tutorial/images/overview.drawio.svg) to open and edit it in draw.io. Grey labels are context that already exists; bold labels are what the DR Orchestrator creates.

1. The backend runs on IBM Cloud Code Engine.
2. PostgreSQL stores state.
3. Snapshots and replication protect VPC resources.

## Get the app

The app is open source. Download it with Git, then follow the Quick Start section:

```bash
git clone https://github.com/neil1taylor/vpc-dr-orchestrator.git vpc_dr
cd vpc_dr
```

To learn it step by step, follow the [tutorials](tutorial/README.md). They run on your own computer with sample data and need no IBM Cloud account.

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
