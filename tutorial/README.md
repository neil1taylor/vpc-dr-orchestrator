# Follow the DR Orchestrator CLI tutorials from setup to cloud

A hands-on, terminal-first walkthrough of every feature in the DR Orchestrator platform. No browser required — just `curl`, `jq`, and your terminal.

The app itself is in the [vpc-dr-orchestrator repository](https://github.com/neil1taylor/vpc-dr-orchestrator). Its [README](https://github.com/neil1taylor/vpc-dr-orchestrator#readme) says how to get and run the app.

## What You Will Build

Over 13 tutorials (tutorials 01 and 13 each have two parts) you will set up a local development environment, discover VPC resources, define disaster-recovery applications across four protection tiers, configure replication schedules, execute failover and failback workflows, generate Terraform for topology cloning, run sandbox DR tests, produce executive and compliance reports, manage integrations and multi-tenant MSP hierarchies, and finally deploy the full stack to IBM Cloud.

![Follow the 13 DR Orchestrator tutorials in order: Set up the app and verify it; Discover, group and replicate; Recover and test; Report and manage; Deploy to IBM Cloud.](images/README.drawio.svg)

[Download the diagram](images/README.drawio.svg) to open and edit it in draw.io. Grey labels are context that already exists; bold labels are the tutorials in this series.

1. Set up the app and verify it.
2. Discover, group and replicate.
3. Recover and test.
4. Report and manage.
5. Deploy to IBM Cloud.

## Prerequisites

The required tools are:

| Tool | Version | Check |
|------|---------|-------|
| Python | 3.12+ | `python3 --version` |
| Node.js | 20+ | `node --version` |
| Docker or Podman | Latest | `docker --version` or `podman --version` |
| curl | Any | `curl --version` |
| jq | 1.6+ | `jq --version` |
| make | Any | `make --version` |

The optional tools, for the "Real IBM Cloud" sections, are:

| Tool | Version | Check |
|------|---------|-------|
| IBM Cloud CLI | Latest | `ibmcloud version` |
| Terraform | 1.5+ | `terraform version` |
| IBM Cloud CLI plugins | vpc-infrastructure, code-engine | `ibmcloud plugin list` |

## Two Learning Paths

### Mock Mode (Default)

Every tutorial works out of the box with **no IBM Cloud account**. The backend ships with a mock provider that returns realistic VPC data — three VPCs, dozens of instances, storage volumes, networking resources, and snapshots. All `curl` commands in the tutorials target the local dev server at `http://localhost:8080`.

### Real IBM Cloud Mode

Sections marked with the heading **Real IBM Cloud** show how to run the same operations against a live IBM Cloud account. These require an API key, the `ibmcloud` CLI, and (for deployment) Terraform. You can skip these sections entirely or come back to them later.

## Tutorial Map

| # | File | Summary |
|---|------|---------|
| 01 | [Setup and First Run, part 1](01-setup-and-first-run.md) | Clone, install, migrate, seed, start the backend |
| 01 | [Setup and First Run, part 2](01-setup-and-first-run-part-2.md) | Start the frontend, verify health, readiness and seed data |
| 02 | [Connect Account and Discover](02-connect-account-and-discover.md) | Connect IBM Cloud account, run VPC discovery scan, AI grouping |
| 03 | [Applications and Resources](03-applications-and-resources.md) | Create DR applications, assign resources, check confidence |
| 04 | [Replication and Snapshots](04-replication-and-snapshots.md) | Schedule snapshots, on-demand capture, cross-region copy |
| 05 | [Recovery: Failover](05-recovery-failover.md) | Initiate failover, monitor progress, confirm gates |
| 06 | [Recovery: Failback](06-recovery-failback.md) | Return to primary site after failover completes |
| 07 | [Topology and Terraform](07-topology-and-terraform.md) | Clone VPC networking, review Terraform executions |
| 08 | [DR Testing](08-dr-testing.md) | Run sandbox tests, create recurring schedules |
| 09 | [Cost, Confidence, and Reports](09-cost-confidence-reports.md) | Cost estimation, dashboards, executive/compliance reports, AI insights |
| 10 | [Advanced Protection](10-advanced-protection.md) | Standby infrastructure, continuous replication, DR agents |
| 11 | [Runbooks, Drift, and Alerts](11-runbooks-drift-alerts.md) | AI runbooks, drift detection, alert management, anomalies |
| 12 | [Integrations, MSP, and Settings](12-integrations-msp-settings.md) | Slack/PagerDuty webhooks, multi-tenancy, API keys, email |
| 13 | [Deploy to IBM Cloud, part 1](13-deploy-to-ibm-cloud.md) | Build and push images, Terraform deployment, migrations |
| 13 | [Deploy to IBM Cloud, part 2](13-deploy-to-ibm-cloud-part-2.md) | Production config, endpoints, update, teardown |

## Conventions

All tutorials follow these conventions:

**Base URL** — set once in tutorial 01 and reused everywhere:

```bash
export BASE_URL=http://localhost:8080
```

**Shell variables** — IDs returned by API calls are saved for later use:

```bash
ACCOUNT_ID=$(curl -s $BASE_URL/api/v1/settings/accounts | jq -r '.[0].id')
```

**Formatted output** — every `curl` pipes through `jq`:

```bash
curl -s $BASE_URL/api/v1/health | jq
```

**Expected responses** — shown as fenced JSON blocks after each command.

**Real IBM Cloud sections** — clearly marked with a heading and can be skipped.

## Quick Reference: Make Commands

| Command | Description |
|---------|-------------|
| `make dev-db` | Start PostgreSQL in Docker/Podman |
| `make dev-backend` | Start FastAPI on :8080 with hot reload |
| `make dev-frontend` | Start Vite dev server on :5173 |
| `make dev-all` | Start all services via Docker Compose |
| `make migrate` | Run database migrations |
| `make seed` | Load demo data (account + 3 apps) |
| `make test` | Run all tests (pytest + vitest) |
| `make test-backend` | Run pytest only |
| `make test-frontend` | Run vitest only |
| `make test-e2e` | Run Playwright E2E tests |
| `make lint` | Check code style (ruff + eslint) |
| `make format` | Format code (ruff + prettier) |
| `make build` | Build Docker images |
| `make migrate-new msg="..."` | Create a new Alembic migration |

## Getting Started

Start with [Tutorial 01: Setup and First Run](01-setup-and-first-run.md).
