# Evidence for the light pass

- Titles, short descriptions, outcome lists and terms were written from each page's own content; no new facts were added.
- images/failover.drawio.svg: names (us-south source, us-east target, E-Commerce Platform, POST /api/v1/recovery, 85-95% confirmation gate before DNS cutover) come from 03-applications-and-resources.md and 05-recovery-failover.md.
- Example JSON responses keep their sample timestamps; they are sample output, not test dates.

# Evidence for the diagrams

Each diagram shows only names, steps and endpoints that the page it sits on already states. No new facts were added. Layout files are in `diagrams/`.

- images/01-setup-and-first-run.drawio.svg: clone, `.env`, PostgreSQL, migrations, seed data and the backend on port 8080 come from the steps of 01-setup-and-first-run.md.
- images/01-setup-and-first-run-part-2.drawio.svg: health, readiness and seed-data checks come from steps 4 to 6 of the part 2 page.
- images/02-connect-account-and-discover.drawio.svg: account, scan, resources and AI grouping come from steps 2 to 7 of the page.
- images/03-applications-and-resources.drawio.svg: application, protection tier, assigned resources, confidence score and readiness come from steps 1 to 6.
- images/04-replication-and-snapshots.drawio.svg: schedule, snapshot, cross-region copy and RPO check come from steps 1, 4, 5 and 7.
- images/06-recovery-failback.drawio.svg: initiate, confirm and verify come from steps 1 to 4; the failback endpoints are the ones in the page.
- images/07-topology-and-terraform.drawio.svg: clone-topology, Terraform executions and destroy come from steps 1 to 4.
- images/08-dr-testing.drawio.svg: sandbox run, results, history and recurring schedule come from steps 1 to 5.
- images/09-cost-confidence-reports.drawio.svg: cost estimation, dashboards and generated reports come from the page's three main sections.
- images/10-advanced-protection.drawio.svg: standby provisioning and sync, continuous replication, and DR agent registration, commands and heartbeat come from the page's steps. The page does not state in which VPC the agent runs for each step, so the diagram places the agent in the target region as a drawing choice only.
- images/11-runbooks-drift-alerts.drawio.svg: runbooks, drift and alerts come from the page's sections.
- images/12-integrations-msp-settings.drawio.svg: integrations, notification rules, tenants and API keys come from the page's sections.
- images/13-deploy-to-ibm-cloud.drawio.svg and images/13-deploy-to-ibm-cloud-part-2.drawio.svg: images, IBM Container Registry, Terraform, Code Engine, PostgreSQL managed database, endpoints, update and teardown come from the steps of the two parts.
- images/README.drawio.svg: the grouping of tutorials 01 to 13 follows the Tutorial Map in the README.
- images/overview.drawio.svg: Code Engine control plane, PostgreSQL, snapshots and replication come from the Architecture list in the root README and CLAUDE.md.
