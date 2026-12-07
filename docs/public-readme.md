# IBM Cloud DR Orchestrator

The DR Orchestrator is a web application and API that protects IBM Cloud VPC applications. You name an application, choose a protection level, and the DR Orchestrator schedules snapshots, copies them to another region and guides a failover and failback. It also generates Terraform to clone a VPC's networking, runs sandbox DR tests, and produces cost and confidence reports.

![How the DR Orchestrator protects a VPC: The backend runs on IBM Cloud Code Engine; PostgreSQL stores state; Snapshots and replication protect VPC resources.](tutorial/images/overview.drawio.svg)

The backend is Python with FastAPI and PostgreSQL. The front end is React with the Carbon design system. Terraform files deploy both to IBM Cloud Code Engine.

This is not an IBM product. It is not supported by IBM.

## Status

Early, and not released. The backend and front end have unit tests. In its default mock mode the backend returns built-in sample VPC data, so you can try every feature on your own computer with no IBM Cloud account.

These things are not shown:

- **The tutorial pages have not been run from start to finish.** They were written from the source code, the mock provider and the product requirements. The example responses in them are samples built from the response definitions in `backend/app/schemas`. They were never captured from a running backend, so the values and the timestamps in your output will differ.
- No record here shows the DR Orchestrator running against a live IBM Cloud account, and no failover has been tested on real VPC resources.
- The automated checks are not all clean. With the newest test libraries many backend tests fail on an event-loop error; with `pytest-asyncio` 0.24 all but four pass. The front end tests pass, but `npm run build` stops with a type error in `vite.config.ts`. The continuous-integration run in the private source also fails.
- The tutorials say to run `make migrate`, which on its own creates no tables (see "Run it on your own computer"). Add the `make migrate-new msg="initial"` step before it.
- No images are published. The Terraform files deploy images that you build and push to your own registry.

## Requirements

- Python 3.12 or later.
- Node.js 20 or later and npm.
- Podman with `podman-compose` (the `make` commands use it). Docker with Docker Compose also works if you run the compose commands yourself.
- `make`, `curl` and `jq` for the tutorials.

To deploy to IBM Cloud you also need an IBM Cloud account, an API key, the IBM Cloud CLI with the `vpc-infrastructure` and `code-engine` plugins, and Terraform 1.5 or later.

## Get the code

```
git clone https://github.com/commsology/vpc-dr-orchestrator.git
cd vpc-dr-orchestrator
```

## Run it on your own computer

```
cp .env.example .env
make dev-db
cd backend && pip install -e ".[dev]" && cd ..
make migrate-new msg="initial"
make migrate
make seed
make dev-backend
```

`make dev-db` starts PostgreSQL in a container. The repository holds no database migration files, so `make migrate-new` first generates the first one from the models; without it, `make migrate` creates no tables and `make seed` fails. `make migrate` then creates the tables and `make seed` loads a sample account and three applications. The backend then listens on `http://localhost:8080`. Check it with `curl -s http://localhost:8080/api/v1/health | jq`.

In a second terminal, start the front end:

```
cd frontend && npm install && npm run dev
```

Open `http://localhost:5173`.

To run the tests, run `make test`. `make lint` runs the linters.

## Learn it step by step

The tutorials are at <https://www.commsology.com/tutorials/vpc-dr-orchestrator/>. Their source is in `tutorial/`. They use only a terminal, start with setup and a first run, and end with a deployment to IBM Cloud. Read the status section above first: the example responses in them are samples.

## Deploy to IBM Cloud

The Terraform files are in `terraform/`. Copy `terraform/terraform.tfvars.example` to `terraform/terraform.tfvars`, fill in your own values, and follow tutorials 13 part 1 and part 2.

## Licence

Apache License 2.0. See `LICENSE`.

## Contributions

This repository is published from a private source repository, and each publish replaces its files. Pull requests and issues are not accepted here. To contact the author, use the contact details on <https://www.commsology.com>.
