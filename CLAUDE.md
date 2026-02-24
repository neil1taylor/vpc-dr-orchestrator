# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

IBM Cloud DR Orchestrator — a SaaS disaster recovery orchestration platform for IBM Cloud VPC environments. The PRD (`PRD.md`) is the source of truth for all product decisions.

The platform abstracts IBM Cloud's native snapshot, backup, and replication services behind a business-language orchestration layer so cloud operations teams and MSPs can protect, test, and recover applications without deep IBM Cloud API expertise.

## Architecture

**Control plane** runs on IBM Cloud Code Engine (serverless). **DR Agents** are lightweight VSIs (2 vCPU, 4 GB RAM) deployed in source/target VPCs for advanced tiers, communicating via gRPC over private endpoints.

Key services in the control plane:
- Discovery Service — scans VPC resources via IBM Cloud APIs
- Replication Manager — orchestrates snapshot scheduling and cross-region copies
- Failover Controller — executes recovery workflows with confirmation gates
- Topology Cloner — replicates VPC networking via Terraform
- Runbook Engine — customizable pre/post hooks around recovery steps
- AI Assist — watsonx.ai integration for runbook generation

**Data layer:** PostgreSQL (state), Cloud Object Storage (configs, reports, artifacts).

**Frontend:** React with IBM Carbon Design System (Carbon 11 + Carbon for IBM Products). Custom D3.js for topology maps.

## Core Design Philosophy

"Infrastructure-invisible orchestration" with three abstraction layers:
1. **Business View** (default) — confidence scores, natural-language status
2. **Application Architecture View** — topology diagrams, protection tiers
3. **Infrastructure Detail** — VSI-level metrics, snapshot timestamps, Terraform state

All UI surfaces default to Layer 1; technical detail is always one click away but never the primary surface.

## DR Tiers

| Tier | User Name | RPO | RTO | Infrastructure |
|------|-----------|-----|-----|----------------|
| Cold | Essential | 24h | 4-8h | None pre-provisioned |
| Warm | Business | 1-4h | 1-2h | VPC networking pre-provisioned |
| Hot | Critical | 15-60 min | 15-30 min | Full stack pre-provisioned (stopped) |
| Continuous | Always On | Near-zero | Minutes | Fully running standby |

Essential and Business tiers operate agentless; Critical and Always On require DR Agent VSIs.

## IBM Cloud Services Consumed

VPC API, Block Storage Snapshots, Cross-Region Snapshot Copy, File Storage Replication, Backup for VPC, Backup and Recovery (BRS), Code Engine, Cloud Object Storage, DNS Services, Event Notifications, Activity Tracker, watsonx.ai, Terraform IBM Cloud provider.

## Phased Roadmap

- **Phase 1 (MVP):** Onboarding wizard, Essential/Business tiers (agentless), VPC discovery with AI grouping, basic topology cloning, snapshot scheduling, recovery workflow with progress narrative, confidence dashboard, cost estimation
- **Phase 2 (Production Ready):** Critical tier + DR Agent, full topology cloning (LBs, VPNs), automated sandbox testing, full failover/failback, BRS integration, drift detection, Slack/PagerDuty, compliance reporting
- **Phase 3 (Scale):** MSP multi-tenancy, AI runbook generation, Continuous tier, anomaly detection, Kubernetes DR, multi-cloud sources, ServiceNow integration

## Tech Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2.0 (async + asyncpg), Alembic, pydantic-settings
- **Frontend:** React 18, Vite, TypeScript, IBM Carbon Design System, TanStack Query, Zustand, Axios
- **Database:** PostgreSQL 16
- **Linting:** ruff (backend), ESLint + Prettier (frontend)
- **Testing:** pytest + pytest-asyncio (backend), Vitest + React Testing Library (frontend), Playwright (E2E)
- **Deployment:** Docker, IBM Cloud Code Engine (separate frontend + backend apps)
- **IaC:** Terraform with IBM Cloud provider

## Project Structure

```
backend/         Python FastAPI backend
  app/
    api/v1/      API routers (health, applications, discovery, recovery, etc.)
    models/      SQLAlchemy ORM models (2.0 mapped_column syntax)
    schemas/     Pydantic request/response models
    services/    Business logic (no FastAPI deps)
    providers/   Cloud provider abstraction (Protocol-based)
    db/          Async engine, session factory
  tests/         pytest tests
  alembic/       Database migrations

frontend/        React + Vite frontend
  src/
    api/         Axios client + per-resource API modules
    hooks/       TanStack Query wrappers
    stores/      Zustand stores (auth, notifications, UI)
    components/  React components (layout, common, domain)
    pages/       Route-level page components
    types/       TypeScript type definitions
    utils/       Constants, formatters, confidence helpers

e2e/             Playwright end-to-end tests
terraform/       IBM Cloud deployment IaC
```

## Development Commands

```bash
make dev-db          # Start PostgreSQL in Docker
make dev-backend     # FastAPI with hot reload on :8080
make dev-frontend    # Vite dev server on :5173
make dev-all         # Docker Compose (all services)

make test            # Run all tests (pytest + vitest)
make test-backend    # pytest only
make test-frontend   # vitest only
make test-e2e        # Playwright

make lint            # ruff check + eslint
make format          # ruff format + prettier

make migrate         # Run Alembic migrations
make migrate-new msg="description"  # Create new migration
make build           # Build Docker images
```

## Backend Conventions

- All dependencies managed in `backend/pyproject.toml` (no requirements.txt)
- Config via pydantic-settings in `app/config.py` (reads from env vars / .env)
- API versioned under `/api/v1/`
- Health check: `GET /api/v1/health`
- CORS configured for dev (localhost:5173) and prod (Code Engine URL)
- Provider pattern uses Protocol (structural typing) for cloud abstractions
- Tests use httpx AsyncClient with ASGITransport

## Frontend Conventions

- Path aliases: `@/` maps to `src/`
- Server state: TanStack Query hooks in `src/hooks/`
- Client state: Zustand stores in `src/stores/`
- API client in `src/api/client.ts` with auth interceptor and 401 handling
- Pages use lazy loading via React Router
- Carbon Design System Theme: `g100` (dark)
- Vite proxies `/api` → `localhost:8080` in development

## Key Non-Functional Targets

- Discovery scan (500 resources): < 2 min
- Dashboard load: < 3s
- API 95th percentile: < 500ms
- Failover initiation to first action: < 30s
- Control plane uptime: 99.9%
