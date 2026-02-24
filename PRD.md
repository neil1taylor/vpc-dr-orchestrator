# IBM Cloud DR Orchestrator — Product Requirements Document

**Version:** 1.3
**Date:** February 18, 2026
**Status:** Draft
**Author:** Neil Taylor / Claude AI

**Change Log:**
- v1.0 — Initial PRD with core features, architecture, and phased roadmap
- v1.1 — Added UX Philosophy & Abstraction Model (Section 3), IBM Cloud Backup and Recovery integration (Section 7.10), redesigned navigation for business-language approach, updated roadmap to reflect application-centric MVP
- v1.2 — Expanded competitive landscape (Appendix B) with detailed analysis of AWS DRS, Azure ASR, GCP, RackWare, and Wanclouds; added feature comparison matrix and differentiation summary
- v1.3 — Added Competitive Lessons (Appendix C) with 11 features to adopt from AWS DRS, Zerto, Azure ASR, RackWare, and Wanclouds; updated all three phases of roadmap with lesson references; introduced agentless mode for Essential/Business tiers

---

## 1. Executive Summary

IBM Cloud DR Orchestrator is a SaaS-based disaster recovery orchestration platform purpose-built for IBM Cloud VPC environments. It abstracts the complexity of IBM Cloud's native snapshot, backup, and replication capabilities behind an intuitive orchestration layer — enabling cloud operations teams and managed service providers to define, automate, test, and execute disaster recovery plans without needing deep expertise in IBM Cloud APIs, CLI, or console workflows.

The product supports four DR tiers (cold, warm, hot, and continuous) mapped to IBM Cloud primitives, with fully automated VPC topology cloning, scheduled non-disruptive testing, AI-assisted runbook generation, and a confidence dashboard that provides both executive and operational views of DR readiness.

Built with IBM's Carbon Design System, DR Orchestrator looks and feels like a native IBM Cloud experience while operating as an independent orchestration layer above the infrastructure.

---

## 2. Problem Statement

Organizations running workloads on IBM Cloud VPC face several challenges when implementing disaster recovery:

**Fragmented tooling.** DR requires coordinating across multiple IBM Cloud services — Block Storage snapshots, File Storage replication, Backup for VPC policies, VPC networking, DNS, and load balancers. Each has its own API, CLI commands, and console workflows. There is no unified DR orchestration layer.

**Manual VPC topology recreation.** When failing over to a DR region, teams must manually recreate VPC networking constructs (subnets, security groups, ACLs, routing tables, public gateways, VPN gateways, load balancers) or maintain complex Terraform configurations. IP addressing changes between regions add further complexity.

**No confidence in recoverability.** Without automated, non-disruptive testing, teams cannot validate that their DR plans actually work. Most organizations discover failures during actual disasters — the worst possible time.

**Operational burden on skilled staff.** Current approaches require deep IBM Cloud expertise to configure snapshot consistency groups, cross-region copies, backup policies, and failover procedures. This expertise is scarce and expensive.

**No unified RPO/RTO tracking.** Teams lack real-time visibility into whether their recovery point and recovery time objectives are being met across their entire VPC estate.

---

## 3. UX Philosophy & Abstraction Model

DR Orchestrator's core design principle is **"infrastructure-invisible orchestration"** — the user operates at the level of business applications and protection intent, never at the level of cloud primitives. Every interaction is designed so that a business-savvy IT manager who has never opened the IBM Cloud console can confidently protect, test, and recover their applications.

### 3.1 Design Principles

**Principle 1: "Name it, tier it, forget it."**
The fundamental interaction model. Users name their applications ("Online Store", "Payroll", "Customer Portal"), assign a protection level, and the system handles everything else. Discovery + AI maps the application name to the underlying infrastructure automatically. The user confirms with a visual application diagram — not a resource inventory table.

**Principle 2: Applications, not infrastructure.**
The entire UI is organized around applications — the things the business cares about — not VSIs, volumes, subnets, or snapshots. The user never needs to know what a "snapshot consistency group" is. They see "Your Online Store's data is being copied to your recovery site every 15 minutes" instead.

**Principle 3: Confidence language, not metric language.**
Status is communicated in natural sentences that answer the question a human actually asks: "Am I protected? How fresh is my backup? How fast can I recover?" For example, instead of displaying "RPO: 14 min | RTO: 18 min | Replication: healthy | Last snapshot: 2026-02-18T14:32Z", the system shows:

> "Your **Online Store** can recover in about **18 minutes** using data that's no more than **14 minutes old**. Last verified: 3 hours ago."

Technical metrics remain available — but behind an "advanced details" drawer, not on the primary surface.

**Principle 4: Recovery as intent, not procedure.**
During a recovery event, the operator expresses intent ("Recover Online Store to the latest available state") and watches a progress narrative: "Starting databases... Connecting application servers... Verifying health checks... Routing traffic to recovery site... Done." They do not see VSI IDs, volume attachment operations, or Terraform execution logs. An "advanced" panel is always available for operators who need to intervene, pause, skip, or override a step — but the default path requires zero infrastructure knowledge.

**Principle 5: Infrastructure behind the curtain.**
The system knows about VSIs, CIDR blocks, security group rules, cross-region snapshot copies, and Terraform state — but surfaces this only when the user deliberately opens the hood. Think of it like driving a car: you control speed, direction, and destination. The engine, transmission, and fuel injection exist but are invisible unless you choose to look.

**Principle 6: Progressive disclosure, never hiding.**
The system is not dumbed down — it is layered. Every business-language summary can be expanded to reveal the technical detail beneath it. An IT Director sees "Online Store — Protected (Gold)" and a confidence score. A Cloud Architect clicks through and sees the application topology diagram. An engineer clicks further and sees individual VSI replication status. Nothing is hidden; the depth is always one click away.

### 3.2 Abstraction Layers

The UI presents three layers. Every screen defaults to Layer 1 and allows drill-down.

```
┌─────────────────────────────────────────────────────────┐
│  LAYER 1: Business View (default)                       │
│                                                         │
│  "Your 6 applications are protected."                   │
│  "Online Store can recover in ~18 min."                 │
│  "Last DR test passed 4 days ago."                      │
│  Confidence Score: 94/100                               │
│                                                         │
│  ─ ─ ─ ─ ─ ─ ─ ─ click to expand ─ ─ ─ ─ ─ ─ ─ ─ ─   │
│                                                         │
│  LAYER 2: Application Architecture View                 │
│                                                         │
│  Visual topology: [Web] → [API] → [Database]            │
│  Protection tier: Gold (recovery < 20 min)              │
│  Data freshness per component: 12 min / 12 min / 8 min │
│  Recovery sequence: Database → API → Web → Traffic      │
│                                                         │
│  ─ ─ ─ ─ ─ ─ ─ ─ click to expand ─ ─ ─ ─ ─ ─ ─ ─ ─   │
│                                                         │
│  LAYER 3: Infrastructure Detail (advanced)              │
│                                                         │
│  VSI: ecom-web-01 (bx2-4x16) — us-south-1              │
│  Volumes: boot (100GB), data (500GB)                    │
│  Last snapshot: 2026-02-18T14:32Z (consistency group)   │
│  Cross-region copy: us-east, completed 14:34Z           │
│  Replication policy: every 15 min, retain 48 copies     │
│  Terraform state: synced, no drift                      │
└─────────────────────────────────────────────────────────┘
```

### 3.3 Protection Tiers as Business Language

Instead of Cold/Warm/Hot (which are industry terms that may confuse non-technical users), the UI presents protection levels using business-impact language. The technical tier names remain in documentation and the advanced layer.

| User-Facing Name | Internal Tier | What the User Sees |
|---|---|---|
| **Essential** | Cold | "Your data is backed up daily. Recovery takes 4–8 hours. Best for systems where some downtime is acceptable." |
| **Business** | Warm | "Your data is backed up every few hours. Recovery takes 1–2 hours. Good for systems your team uses daily." |
| **Critical** | Hot | "Your data is backed up every 15 minutes. Recovery takes under 30 minutes. For systems your customers depend on." |
| **Always On** | Continuous | "Your data is continuously replicated. Recovery is near-instant. For systems that can never go down." |

Users select by answering a simple question: **"What happens if this application is unavailable?"**

- "People are inconvenienced but can wait" → Essential
- "Internal teams can't do their work" → Business
- "Customers are directly affected" → Critical
- "Revenue stops or safety is at risk" → Always On

### 3.4 Application Onboarding Flow

The onboarding experience is conversational, not form-driven.

**Step 1 — "What do you call this application?"**
Free-text name. Examples shown: "Online Store", "HR Portal", "Data Warehouse".

**Step 2 — "What happens if it goes down?"**
Four plain-language options (maps to protection tiers above). Visual cards with icons, not a dropdown.

**Step 3 — "Let us find it."**
The system scans the connected IBM Cloud account and uses AI to identify the infrastructure that likely belongs to this application — based on naming patterns, tags, network connectivity, and resource grouping. Results shown as a visual diagram: "We found 3 servers, 2 databases, and 1 load balancer that look like they belong to your Online Store."

**Step 4 — "Does this look right?"**
Interactive diagram where the user can add or remove components. Drag-and-drop from an "unassigned resources" sidebar. No resource IDs shown — just friendly names and icons (server, database, storage, network).

**Step 5 — "Where should we recover to?"**
Map-based region picker. "If something happens in Dallas, we'll recover your app in Washington DC." The system shows estimated recovery time and data freshness for the selected tier and region pair.

**Step 6 — "You're protected."**
Confirmation screen with the confidence statement: "Your Online Store is now protected. It can recover in about 18 minutes with data no more than 15 minutes old. We'll test this automatically every month and let you know the results."

Total time: under 10 minutes. Zero infrastructure decisions required.

### 3.5 Recovery Experience

**Normal state — Confidence view:**
The home screen shows a simple, scannable list of applications with their protection status. Each row is a natural sentence:

> "**Online Store** — Protected (Critical). Can recover in ~18 min with data ≤ 15 min old. Last test: passed, 4 days ago."

> "**HR Portal** — Protected (Business). Can recover in ~90 min with data ≤ 2 hours old. Last test: passed, 12 days ago."

> "**Dev Environment** — Protected (Essential). Can recover in ~6 hours with data ≤ 24 hours old. Test overdue (45 days)." ⚠️

**Crisis state — Recovery flow:**

1. User clicks **"Recover"** on an application
2. System shows: "Recover **Online Store** to its most recent state (data from 12 minutes ago)? Recovery will take approximately 18 minutes."
3. Options: **"Recover Now"** (primary) | "Choose a different point in time" | "Advanced options"
4. After confirmation, a live progress narrative appears:

```
Recovering Online Store...

✓ Preparing recovery environment in Washington DC        [00:00]
✓ Restoring database data (12 minutes old)               [02:14]
✓ Starting database servers                              [04:30]
● Starting application servers...                        [06:45]
○ Verifying health checks
○ Routing customer traffic to recovery site
○ Notifying your team

Estimated time remaining: ~11 minutes
```

Each step is described in plain language. No VSI IDs, no volume names, no API calls. The "Advanced" drawer on the right side shows the infrastructure-level detail for operators who want it.

### 3.6 Notification Language

All notifications follow the same business-language principle:

**Instead of:** "Alert: RPO SLA breach — protection group pg-ecom, current RPO 47min exceeds target 15min. Snapshot sn-a8f2c failed at 14:32Z. Error: rate limit exceeded on VPC API."

**The user sees:** "⚠️ **Online Store** — Your data backup is running behind schedule. The most recent backup is 47 minutes old (your target is 15 minutes). We're working on catching up and will let you know when it's resolved. If this continues, your recovery data may be less fresh than expected."

The technical root cause (API rate limit, snapshot failure ID, etc.) is available via a "See technical details" link for operators who need it.

---

## 4. Target Users

### 4.1 Enterprise Cloud Operations Teams
Internal teams managing DR for their organization's IBM Cloud VPC environments. They need a self-service platform that reduces the operational burden of DR management and provides confidence that recovery plans will work when needed.

**Personas:**
- **Cloud Architect** — Defines DR strategy, selects tiers, configures protection groups, and sets RPO/RTO targets.
- **Cloud Operations Engineer** — Monitors replication health, responds to alerts, executes failover/failback procedures, and runs DR tests.
- **IT Director / VP Infrastructure** — Needs executive-level DR readiness reporting for board presentations, audit responses, and compliance documentation.

### 4.2 Managed Service Providers (MSPs)
MSPs managing DR across multiple IBM Cloud tenants. They need multi-tenant capabilities, client-level reporting, and the ability to standardize DR practices across their customer base.

**Personas:**
- **MSP DR Architect** — Designs and implements DR strategies across multiple client environments using standardized templates.
- **MSP Operations Center** — Monitors DR health across all client tenants from a single pane of glass and responds to incidents.
- **MSP Account Manager** — Uses client-facing reports to demonstrate DR compliance and value during business reviews.

---

## 5. Architecture Overview

### 5.1 Deployment Model

DR Orchestrator runs as a SaaS application on IBM Cloud Code Engine (control plane) with lightweight agents deployed as VSIs within each protected VPC.

```
┌─────────────────────────────────────────────────────────┐
│                   IBM Cloud Code Engine                  │
│  ┌─────────────┐  ┌──────────────┐  ┌───────────────┐  │
│  │  Web UI      │  │  API Gateway │  │  Scheduler    │  │
│  │  (Carbon)    │  │  (REST/gRPC) │  │  (Cron Jobs)  │  │
│  └──────┬───────┘  └──────┬───────┘  └──────┬────────┘  │
│         │                 │                  │           │
│  ┌──────┴─────────────────┴──────────────────┴────────┐  │
│  │              Orchestration Engine                   │  │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────────┐  │  │
│  │  │ Discovery  │ │ Replication│ │ Failover       │  │  │
│  │  │ Service    │ │ Manager    │ │ Controller     │  │  │
│  │  └────────────┘ └────────────┘ └────────────────┘  │  │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────────┐  │  │
│  │  │ Topology   │ │ Test       │ │ Runbook        │  │  │
│  │  │ Cloner     │ │ Manager    │ │ Engine         │  │  │
│  │  └────────────┘ └────────────┘ └────────────────┘  │  │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────────┐  │  │
│  │  │ AI Assist  │ │ Metrics    │ │ Alert          │  │  │
│  │  │ (watsonx)  │ │ Collector  │ │ Manager        │  │  │
│  │  └────────────┘ └────────────┘ └────────────────┘  │  │
│  └────────────────────────────────────────────────────┘  │
│                                                          │
│  ┌────────────────────────────────────────────────────┐  │
│  │                 Data Layer                          │  │
│  │  PostgreSQL (state)  │  COS (configs, reports)     │  │
│  └────────────────────────────────────────────────────┘  │
└──────────────────────┬───────────────────────────────────┘
                       │ IBM Cloud API (VPC, Snapshots,
                       │ Backup, DNS, LB, Terraform)
          ┌────────────┴────────────┐
          │                         │
  ┌───────┴────────┐       ┌───────┴────────┐
  │  Source VPC     │       │  Target VPC    │
  │  (Production)  │       │  (DR Region)   │
  │  ┌──────────┐  │       │  ┌──────────┐  │
  │  │  DR Agent │  │       │  │  DR Agent │  │
  │  │  (VSI)   │  │       │  │  (VSI)   │  │
  │  └──────────┘  │       │  └──────────┘  │
  └────────────────┘       └────────────────┘
```

### 5.2 Agent Architecture

DR Agents are lightweight VSIs (2 vCPU, 4 GB RAM) deployed in each protected VPC. They handle:

- Local snapshot orchestration via IBM Cloud API calls from within the VPC
- Application-level consistency (quiescing databases, flushing caches) via pre/post snapshot hooks
- Health checking of protected workloads
- Bandwidth and latency measurements between source and target regions
- Heartbeat reporting to the control plane

Agents communicate with the control plane over encrypted gRPC channels via IBM Cloud private endpoints, ensuring no data traverses the public internet.

### 5.3 IBM Cloud Services Consumed

| Service | Usage |
|---|---|
| **Code Engine** | Control plane hosting (web UI, API, scheduler, orchestration engine) |
| **Block Storage Snapshots** | Point-in-time volume snapshots with consistency groups for multi-volume VSIs |
| **Cross-Region Snapshot Copy** | Replicating block storage snapshots to DR region |
| **File Storage Cross-Region Replication** | Continuous replication of file shares with RPO as low as 1 hour |
| **Backup for VPC** | Automated, policy-driven snapshot scheduling with tag-based targeting |
| **VPC API** | Discovery, topology cloning, networking configuration |
| **Terraform Provider** | Infrastructure-as-code for VPC topology replication |
| **Cloud Object Storage** | Storing DR configurations, reports, runbook artifacts, cold-tier backups |
| **DNS Services** | Automated DNS failover during recovery operations |
| **watsonx.ai** | AI-assisted runbook generation and topology analysis |
| **Event Notifications** | Alert delivery (email, Slack, PagerDuty, webhook) |
| **Backup and Recovery (BRS)** | Agent-based, application-consistent backup for databases (MSSQL, SAP HANA, Oracle) and file/folder-level protection |
| **Activity Tracker** | Audit logging of all DR operations |

---

## 6. DR Tier Definitions

DR Orchestrator supports four tiers, each mapping to specific IBM Cloud primitives, RPO/RTO targets, and cost profiles. Users assign protection groups to tiers based on their business criticality.

### 6.1 Cold Tier

**Use case:** Non-critical workloads, development environments, archival systems.

| Attribute | Value |
|---|---|
| **RPO** | 24 hours |
| **RTO** | 4–8 hours |
| **Mechanism** | Scheduled snapshots via Backup for VPC policies, cross-region copies to COS and/or target region snapshot repository |
| **Target infrastructure** | None pre-provisioned; VPC topology and VSIs created on-demand during recovery |
| **Snapshot frequency** | Daily (configurable) |
| **Cost profile** | Lowest — pay only for snapshot storage and cross-region copy bandwidth |

**IBM Cloud primitives used:**
- Backup for VPC (tag-based, policy-driven scheduled snapshots)
- Snapshot consistency groups (multi-volume crash-consistent snapshots per VSI)
- Cross-region snapshot copy (replicate snapshots to DR region)
- COS (optional secondary backup of snapshot metadata and configurations)

**Recovery workflow:**
1. Orchestrator provisions target VPC topology from stored configuration (Terraform-driven)
2. Restores volumes from most recent cross-region snapshot copies
3. Provisions VSIs with restored boot and data volumes
4. Configures networking (security groups, ACLs, load balancers)
5. Executes post-recovery runbook (DNS cutover, health checks, application startup sequencing)

### 6.2 Warm Tier

**Use case:** Business applications with moderate availability requirements — ERP, CRM, internal tools.

| Attribute | Value |
|---|---|
| **RPO** | 1–4 hours |
| **RTO** | 1–2 hours |
| **Mechanism** | Frequent snapshots with cross-region copy + File Storage cross-region replication + pre-provisioned target VPC networking |
| **Target infrastructure** | VPC networking pre-provisioned (subnets, security groups, ACLs, load balancers); VSIs provisioned on-demand during recovery |
| **Snapshot frequency** | Every 1–4 hours (configurable) |
| **Cost profile** | Moderate — snapshot storage, cross-region bandwidth, pre-provisioned networking resources |

**IBM Cloud primitives used:**
- All Cold Tier primitives, plus:
- File Storage cross-region replication (RPO as low as 1 hour for file shares)
- Pre-provisioned VPC topology in target region (maintained by Orchestrator)
- Fast restore snapshots (optional, for reduced volume restoration time)

**Recovery workflow:**
1. Target VPC networking already exists (pre-provisioned and maintained by Orchestrator)
2. Restores volumes from most recent snapshots (fast restore if enabled)
3. Provisions VSIs with restored volumes
4. Attaches to pre-configured load balancers and security groups
5. Executes post-recovery runbook

### 6.3 Hot Tier

**Use case:** Mission-critical production workloads — customer-facing applications, transaction processing, databases.

| Attribute | Value |
|---|---|
| **RPO** | 15–60 minutes |
| **RTO** | 15–30 minutes |
| **Mechanism** | High-frequency snapshots + cross-region replication + pre-provisioned target VSIs in stopped state |
| **Target infrastructure** | Full stack pre-provisioned: VPC networking, VSIs (stopped), load balancers, DNS pre-configured for failover |
| **Snapshot frequency** | Every 15–60 minutes (configurable) |
| **Cost profile** | Higher — pre-provisioned (stopped) VSIs, frequent snapshot storage, cross-region bandwidth |

**IBM Cloud primitives used:**
- All Warm Tier primitives, plus:
- Pre-provisioned VSIs in stopped state in target region
- DNS Services with health-check-based failover configuration
- Load balancer pre-configuration with backend pools ready for activation
- Application-level pre/post snapshot hooks via DR Agent for database consistency

**Recovery workflow:**
1. Restores latest snapshot data to pre-provisioned volumes
2. Starts pre-provisioned VSIs
3. DR Agent runs application startup sequence and health checks
4. Activates load balancer backend pools
5. DNS failover triggers (automated or manual confirmation)
6. Executes post-recovery runbook (cache warming, connection draining, notification)

### 6.4 Continuous Tier (Stretch Goal — Phase 3)

**Use case:** Zero-tolerance workloads — financial trading, real-time analytics, patient-facing healthcare systems.

| Attribute | Value |
|---|---|
| **RPO** | Near-zero (seconds) |
| **RTO** | Minutes |
| **Mechanism** | Application-level continuous replication (database replication, COS replication) + hot standby infrastructure |
| **Target infrastructure** | Fully running standby environment with active replication |
| **Cost profile** | Highest — full duplicate infrastructure running continuously |

**Note:** This tier goes beyond IBM Cloud's native snapshot-based capabilities and requires application-level replication (e.g., PostgreSQL streaming replication, MySQL Group Replication, application-specific data sync). The Orchestrator provides the orchestration framework; actual data replication is application-specific and configured via runbook hooks.

---

## 7. Core Features

### 7.1 Discovery & Inventory

**Automated VPC discovery** that scans a connected IBM Cloud account and builds a complete inventory of VPC resources.

**Resources discovered:**
- VPCs, subnets, address prefixes, routing tables
- Virtual Server Instances (profiles, images, volumes, network interfaces)
- Block Storage volumes (boot and data, encryption keys)
- File Storage shares and mount targets
- Security groups and rules
- Network ACLs and rules
- Load balancers (application and network), pools, members, listeners
- VPN gateways and connections
- Floating IPs
- Public gateways
- Placement groups
- Instance groups and templates
- Dedicated hosts

**Discovery outputs:**
- Interactive topology map (Carbon-styled network diagram)
- Resource inventory table with filtering, sorting, search
- Dependency graph showing relationships between resources
- Estimated DR cost projection per tier

**Refresh:** Discovery runs on a configurable schedule (default: every 6 hours) and on-demand. Changes are tracked and surfaced as alerts if they affect existing protection groups.

### 7.2 Protection Groups

Protection groups are the fundamental unit of DR management. A protection group is a logical collection of VPC resources that share the same DR tier, RPO/RTO targets, and recovery workflow.

**Capabilities:**
- Group resources by application, team, environment, or custom taxonomy
- Assign a DR tier (cold, warm, hot) to each group
- Define RPO and RTO targets per group
- Set recovery priority and sequencing across groups (e.g., "database group recovers before application group")
- Tag-based auto-assignment: resources matching specific IBM Cloud tags are automatically added to protection groups
- Dependency mapping between groups (e.g., Group A depends on Group B being recovered first)

**Example protection group:**

```
Protection Group: "E-Commerce Platform"
├── Tier: Hot
├── RPO Target: 15 minutes
├── RTO Target: 20 minutes
├── Source Region: us-south
├── Target Region: us-east
├── Resources:
│   ├── VSI: ecom-web-01, ecom-web-02, ecom-web-03
│   ├── VSI: ecom-api-01, ecom-api-02
│   ├── VSI: ecom-db-primary, ecom-db-replica
│   ├── Block Storage: ecom-db-data-vol (500 GB)
│   ├── File Share: ecom-shared-assets (200 GB)
│   ├── Load Balancer: ecom-public-alb
│   └── Security Groups: ecom-web-sg, ecom-api-sg, ecom-db-sg
├── Recovery Sequence:
│   1. Database tier (ecom-db-*)
│   2. API tier (ecom-api-*)
│   3. Web tier (ecom-web-*)
│   4. Load balancer activation
│   5. DNS cutover
└── Dependencies: ["Shared Services" group must be recovered first]
```

### 7.3 VPC Topology Cloning (Automated)

One-click automated replication of source VPC topology to a target DR region.

**What gets cloned:**
- VPC with matching address prefixes (remapped to target region's availability zones)
- Subnets with equivalent CIDR allocations
- Security groups and all rules
- Network ACLs and all rules
- Routing tables and routes
- Public gateways
- Load balancers (application and network) with listeners, pools, and health checks
- VPN gateway configurations
- Placement group equivalents
- Instance templates (updated for target region's images and profiles)

**What gets remapped:**
- Availability zones (us-south-1 → us-east-1, etc.)
- CIDR ranges (configurable: keep same or remap)
- Resource names (configurable prefix/suffix)
- Image IDs (mapped to equivalent images in target region)
- Profile names (mapped to equivalent or nearest profiles in target region)
- Encryption keys (mapped to target region's KMS instance)

**Implementation:** DR Orchestrator generates and manages Terraform configurations internally. Users never interact with Terraform directly — the Orchestrator abstracts it entirely. Terraform state is stored securely in COS with versioning and locking.

**Drift detection:** The Orchestrator continuously compares source and target VPC topologies and alerts on drift (e.g., a new security group rule added to source but not reflected in target).

### 7.4 Replication Management

Central management of all data replication across protection groups.

**Dashboard views:**
- Replication status per protection group (healthy, degraded, critical, paused)
- Current RPO achievement vs. target (real-time)
- Snapshot history with success/failure tracking
- Cross-region copy progress and bandwidth utilization
- File Storage replication lag per share
- Storage consumption trends (source and target)

**Automated replication policies:**
- Snapshot scheduling aligned to RPO targets
- Cross-region copy automation triggered on snapshot completion
- Retention policies (number of snapshots to keep, time-based expiry)
- Bandwidth throttling (avoid saturating production network)
- Error retry with exponential backoff
- Alerting on missed RPO windows

### 7.5 Failover & Failback

Orchestrated failover and failback workflows with manual confirmation gates and automated execution.

**Failover types:**
- **Planned failover** — Graceful migration with zero data loss. Quiesces applications, takes final snapshot, copies to target, provisions/starts target infrastructure, validates, cuts over DNS.
- **Unplanned failover** — Emergency recovery using latest available snapshots. Accepts potential data loss up to RPO. Provisions/starts target infrastructure, restores from most recent snapshots, executes runbook.
- **Test failover** — Non-disruptive test in isolated sandbox (see Section 7.6).

**Failover workflow (planned):**

```
1. [Manual]    Initiate failover for protection group
2. [Automated] Quiesce applications via DR Agent hooks
3. [Automated] Take final consistency group snapshot
4. [Automated] Copy snapshot to target region
5. [Automated] Verify snapshot integrity
6. [Gate]      Confirm proceed (optional, configurable)
7. [Automated] Restore volumes in target region
8. [Automated] Start/provision VSIs with restored volumes
9. [Automated] Execute application startup runbook
10. [Automated] Run health checks
11. [Gate]      Confirm DNS cutover
12. [Automated] Update DNS records
13. [Automated] Update load balancer configurations
14. [Automated] Notify stakeholders
15. [Automated] Begin reverse replication (source ← target)
```

**Failback** follows the reverse process, replicating data back to the original region and cutting over.

**Partial failover:** Support for failing over individual protection groups independently, enabling granular recovery operations.

### 7.6 DR Testing

Non-disruptive, automated DR testing that validates recoverability without impacting production or the actual DR target.

**Isolated sandbox testing:**
- Creates a temporary, isolated VPC in the target region (separate from the actual DR target VPC)
- Restores latest snapshots into the sandbox
- Provisions VSIs and networking in the sandbox
- Executes the full runbook in the sandbox environment
- Runs application health checks and custom validation scripts
- Generates a detailed test report
- Tears down the sandbox after testing (configurable retention for debugging)

**Test scheduling:**
- Recurring schedule (e.g., monthly, quarterly) with calendar integration
- On-demand test execution
- Staggered testing across protection groups to manage resource consumption
- Maintenance windows to avoid testing during peak hours

**Full failover drills:**
- Actual failover to DR target with planned cutover and cutback
- Includes DNS cutover and real traffic routing to DR site
- Automated cutback procedure to return to production
- Stakeholder notification and coordination workflow

**Test reporting:**
- Pass/fail status per protection group
- Actual RTO achieved vs. target
- Actual RPO achieved (data freshness) vs. target
- Step-by-step execution log with timestamps
- Failure analysis with root cause suggestions
- Historical test trend (improving or degrading over time)
- Compliance-ready test evidence documentation

### 7.7 Runbook Engine

Automated, customizable runbooks that define the exact sequence of operations during failover, failback, and testing.

**Built-in runbook steps:**
- Snapshot creation and cross-region copy
- Volume restoration
- VSI provisioning and startup
- Load balancer pool activation/deactivation
- DNS record updates
- Security group modifications
- VPN gateway configuration
- Health check execution (HTTP, TCP, ICMP, custom scripts)
- Wait/delay steps
- Manual approval gates
- Notification steps (email, Slack, PagerDuty, webhook)

**Custom script hooks:**
- Pre-snapshot hooks (e.g., database quiesce, application drain)
- Post-snapshot hooks (e.g., database thaw, resume operations)
- Pre-failover hooks (e.g., cache invalidation, session migration)
- Post-failover hooks (e.g., cache warming, connection pool refresh, smoke tests)
- Validation hooks (e.g., data integrity checks, application-specific health validation)

Scripts execute on DR Agents within the VPC and support bash, Python, and Ansible playbooks.

**AI-Assisted Runbook Generation (watsonx integration):**
- Analyzes discovered application topology and resource dependencies
- Suggests optimal recovery sequencing based on resource relationships
- Identifies potential issues (e.g., circular dependencies, missing health checks)
- Generates initial runbook drafts that operators can review and customize
- Learns from test execution results to refine suggestions over time
- Natural language runbook description: operators describe intent ("recover the database first, then the app servers, then enable the load balancer") and AI translates to runbook steps

### 7.8 Reporting & Confidence Dashboard

Two-tier dashboard providing executive and operational views, built entirely with IBM Carbon Design System components.

#### 7.8.1 Executive Dashboard

Designed for IT Directors, VPs, and MSP Account Managers. Answers the question: "Am I protected?"

**Key metrics and visualizations:**
- **DR Readiness Score** — Single aggregate score (0–100) reflecting overall DR health across all protection groups. Based on RPO/RTO compliance, test recency, replication health, and configuration drift.
- **Protection Coverage** — Percentage of VPC resources covered by a protection group vs. unprotected. Donut chart with drill-down.
- **RPO/RTO Compliance** — Trend graph showing what percentage of protection groups are meeting their RPO/RTO targets over the last 30/90/365 days.
- **Last Successful Test** — Per-protection-group indicator showing days since last successful DR test. Color-coded (green < 30 days, yellow 30–90 days, red > 90 days).
- **Cost Summary** — Monthly DR cost broken down by tier, storage, compute, and bandwidth. Trend graph with forecasting.
- **Compliance Status** — Audit-ready summary showing DR policy adherence, test evidence, and change log.

#### 7.8.2 Operational Dashboard

Designed for Cloud Operations Engineers and MSP Operations Centers. Answers the question: "Is everything working right now?"

**Key metrics and visualizations:**
- **Replication Health** — Real-time status of every replication stream. Time-series graph of RPO achievement (actual vs. target) per protection group.
- **Snapshot Success/Failure Rate** — Bar chart of snapshot operations over time, colored by success/failure/partial. Drill-down to individual snapshot details.
- **Cross-Region Copy Throughput** — Bandwidth utilization graph for cross-region snapshot copies. Trend line showing capacity utilization.
- **Replication Lag** — File Storage replication lag per share, with alerting thresholds.
- **Storage Consumption** — Source and target storage usage with growth projections. Alert on approaching quota limits.
- **Agent Health** — Status of all DR Agents across VPCs. Heartbeat monitoring with latency measurements.
- **Active Operations** — Real-time view of any running failover, failback, or test operations with progress tracking.
- **Alert Feed** — Chronological feed of all alerts with severity, acknowledgment status, and resolution tracking.
- **Event Timeline** — Gantt-style timeline of all DR operations (snapshots, copies, tests, failovers) for forensic analysis.

#### 7.8.3 MSP Multi-Tenant View

For MSPs managing multiple clients:
- **Client Overview** — Grid/table of all client tenants with DR readiness score, alert count, and last test date per client.
- **Cross-Client Analytics** — Aggregated metrics across all clients for trend analysis and capacity planning.
- **Client-Specific Reports** — White-labeled PDF/DOCX reports generated per client for business reviews and compliance audits.

### 7.9 Alerting & Notifications

**Alert categories:**
- **RPO at risk** — Replication lag approaching or exceeding RPO target
- **Snapshot failure** — Snapshot or cross-region copy operation failed
- **Agent offline** — DR Agent heartbeat missed
- **Drift detected** — Source and target VPC topology mismatch
- **Test overdue** — Protection group has not been tested within configured interval
- **Storage quota** — Approaching IBM Cloud storage quota limits
- **Configuration change** — Protected resource modified in source VPC

**Delivery channels:**
- In-app notification center
- Email (individual and distribution lists)
- Slack (via webhook)
- PagerDuty (via integration)
- IBM Event Notifications service
- Webhook (custom integrations)

**Alert policies:**
- Configurable severity thresholds per protection group
- Escalation chains with time-based escalation
- Maintenance windows to suppress alerts during planned activities
- Alert grouping and deduplication

### 7.10 IBM Cloud Backup and Recovery (BRS) Integration

DR Orchestrator integrates with IBM Cloud Backup and Recovery as an optional **application-layer data protection** complement to the infrastructure-layer VPC snapshot approach. This creates a dual-layer protection model.

**Why both layers matter:**

| Layer | Mechanism | Strength | Limitation |
|---|---|---|---|
| **Infrastructure** (VPC Snapshots) | Block-level snapshots, consistency groups, cross-region copy | Fast full-VSI recovery, crash-consistent, no agent needed for basic use | Cannot guarantee application-level consistency for databases without pre/post hooks |
| **Application** (BRS) | Agent-based, application-aware backup | True application consistency for MSSQL, SAP HANA, Oracle; file/folder granularity; granular restore (single table, single folder) | Requires BRS agents and connectors; separate management without Orchestrator |

**How the user experiences it:**

The user does not need to understand the dual-layer distinction. During application onboarding (Step 2 of the wizard), when the system detects a database workload (MSSQL, SAP HANA, Oracle, PostgreSQL), it automatically recommends enabling "deep application protection" alongside infrastructure backup. The user sees:

> "We noticed **Online Store** includes a SQL Server database. We recommend enabling **deep database protection** which backs up your database at the application level — so you can restore individual databases or tables, not just the entire server. This works alongside your regular backups for maximum safety."

Toggle: **Enable deep application protection** [On/Off]

Behind the scenes, the Orchestrator provisions BRS connectors (VSIs) in the VPC, installs BRS agents on the database VSIs, creates BRS protection policies aligned to the application's tier, and creates BRS protection groups that map to the application's resources — all via the IBM Cloud Terraform provider's `ibm_backup_recovery_*` resources.

**Capabilities unlocked by BRS integration:**

- **Granular restore** — Recover a single database, table, file, or folder without restoring the entire VSI. Surfaced in the recovery UI as: "What do you want to recover?" → "Everything" | "Just the database" | "Specific files or folders"
- **Application-consistent database backup** — MSSQL VDI-based backup, SAP HANA Backint integration, Oracle RMAN — all managed by BRS agents, orchestrated by DR Orchestrator
- **Dual RPO tracking** — The confidence dashboard shows two data freshness indicators per database application: "Server backup: 14 minutes old" (VPC snapshot) and "Database backup: 45 minutes old" (BRS). The user sees a single combined freshness statement: "Your database can be restored to within 14 minutes (full server) or 45 minutes (database-level)."
- **Linux and Windows file-level backup** — For non-database workloads, BRS provides file/folder-level backup and granular restore capabilities
- **Compliance enhancement** — BRS backups provide an additional, independent backup chain for audit purposes, satisfying requirements for backup diversity

**Architecture with BRS:**

```
┌─────────────────────────────────────────────────┐
│              DR Orchestrator                     │
│         (unified orchestration layer)            │
│                                                  │
│  ┌──────────────────┐  ┌─────────────────────┐  │
│  │ Infrastructure    │  │ Application Layer   │  │
│  │ Layer Manager     │  │ Manager (BRS)       │  │
│  │                   │  │                     │  │
│  │ VPC Snapshots     │  │ BRS Protection      │  │
│  │ Consistency Grps  │  │ Policies & Groups   │  │
│  │ Cross-Region Copy │  │ Agent Management    │  │
│  │ Backup for VPC    │  │ Connector Lifecycle │  │
│  └──────────────────┘  └─────────────────────┘  │
└─────────────────────────────────────────────────┘
         │                        │
    VPC APIs                 BRS APIs
    (snapshots,          (ibm_backup_recovery_*
     volumes)             Terraform resources)
```

**BRS connector management:**
The Orchestrator manages BRS connector VSIs as part of its agent infrastructure. IBM recommends one connector per 10 protected VSIs for concurrent backup capacity. The Orchestrator auto-provisions and scales connectors based on the number of BRS-protected workloads, handles security group rules for connector-to-agent communication, and monitors connector health alongside DR Agent health.

**Phasing:** BRS integration is targeted for Phase 2, with database workload detection in Phase 1 MVP (surfaced as a recommendation with manual BRS setup guidance).

---

## 8. User Interface Design

### 8.1 Design System

The entire UI is built with **IBM Carbon Design System** (@carbon/react) and **Carbon for IBM Products** component library, ensuring visual and interaction consistency with native IBM Cloud products.

**Key design decisions:**
- **Carbon 11** — Latest version with updated tokens, icons, and accessibility improvements.
- **Dark and light themes** — User-selectable, with Carbon's built-in theme support.
- **Left-panel navigation** — Consistent with IBM Cloud console navigation pattern.
- **Data tables** — Carbon DataTable for all tabular views with sorting, filtering, pagination, inline actions.
- **Charts and graphs** — Combination of Carbon Charts (@carbon/charts-react) for standard visualizations and custom D3.js for topology maps and Gantt timelines.
- **Tearsheets** — Carbon for IBM Products Tearsheet component for multi-step configuration workflows (protection group creation, runbook editing, topology cloning).
- **Notifications** — Carbon InlineNotification and ToastNotification for in-app alerts.

### 8.2 Navigation Structure

```
├── Home
│   "Your 6 applications are protected. Confidence: 94/100"
│   Application cards with plain-language status sentences
│
├── My Applications
│   ├── All Applications (card or list view)
│   ├── Protect a New Application (onboarding wizard)
│   └── [Application Detail]
│       ├── Overview ("Online Store can recover in ~18 min...")
│       ├── What's Protected (visual topology diagram)
│       ├── Backup Health (data freshness, backup history)
│       ├── Recovery Plan (plain-language runbook view)
│       ├── Test History ("Last test passed 4 days ago")
│       └── Settings
│
├── Recover  ← prominent, always accessible
│   ├── Recover an Application
│   ├── Active Recoveries (progress narratives)
│   └── Recovery History
│
├── Test
│   ├── Run a Test
│   ├── Scheduled Tests
│   └── Test Results
│
├── Reports
│   ├── Confidence Report (executive-ready)
│   ├── Compliance Evidence
│   ├── Cost Summary
│   └── Generate Report
│
├── Alerts
│   ├── Current Issues (plain-language)
│   ├── History
│   └── Notification Preferences
│
└── Settings
    ├── Cloud Accounts
    ├── Recovery Regions
    ├── Team & Permissions
    └── Advanced (agents, API keys, policies)
```

Note: The navigation uses application-centric language throughout. Infrastructure concepts (protection groups, replication policies, topology cloning, runbooks) exist in the system but are accessed through the application lens or via the "Advanced" section in Settings. The "Recover" item is deliberately prominent and always one click away — in a crisis, the user should never have to hunt for it.

### 8.3 Responsive Design

The UI is designed for desktop-first (1440px+) usage but is responsive down to tablet (768px) for on-call operations. Mobile (< 768px) provides a read-only status view optimized for checking DR health on-the-go.

---

## 9. Multi-Tenancy & Access Control

### 9.1 Tenant Model

- **Account-level isolation** — Each IBM Cloud account connected to DR Orchestrator is a tenant. All resources, configurations, and data are isolated at the account level.
- **MSP super-tenant** — MSPs have a parent tenant with visibility across all managed child tenants. Child tenant data is never visible to other child tenants.

### 9.2 Role-Based Access Control (RBAC)

| Role | Permissions |
|---|---|
| **Administrator** | Full access. Manage IBM Cloud connections, users, settings, and all DR operations. |
| **DR Architect** | Create/edit protection groups, runbooks, replication policies, topology cloning. Cannot manage users or IBM Cloud connections. |
| **Operator** | Execute failover/failback/test operations, acknowledge alerts, view all dashboards. Cannot modify protection group configurations. |
| **Viewer** | Read-only access to dashboards, reports, and alert history. |
| **MSP Admin** | All Administrator permissions across all managed tenants. |
| **MSP Operator** | Operator permissions across all managed tenants. |

### 9.3 IBM Cloud IAM Integration

DR Orchestrator authenticates to IBM Cloud via API keys with scoped IAM service policies. The application guides users through creating a service ID with the minimum required permissions for DR operations.

---

## 10. API & Integrations

### 10.1 REST API

DR Orchestrator exposes a comprehensive REST API for automation and integration. All UI operations are available via API.

**Key endpoints:**
- `GET /api/v1/protection-groups` — List all protection groups
- `POST /api/v1/protection-groups/{id}/failover` — Initiate failover
- `POST /api/v1/protection-groups/{id}/test` — Initiate DR test
- `GET /api/v1/protection-groups/{id}/status` — Get replication status and RPO/RTO metrics
- `GET /api/v1/dashboard/readiness-score` — Get aggregate DR readiness score
- `POST /api/v1/discovery/scan` — Trigger VPC discovery scan
- `GET /api/v1/reports/compliance` — Generate compliance report

### 10.2 Terraform Provider (Future)

A Terraform provider for DR Orchestrator, enabling infrastructure-as-code management of protection groups and DR policies.

### 10.3 Third-Party Integrations

- **ServiceNow** — Automatic incident creation on failover events, change request integration for planned failovers
- **PagerDuty** — Alert escalation and on-call scheduling integration
- **Slack** — Interactive notifications with approve/reject buttons for failover gates
- **Splunk / QRadar** — Event forwarding for SIEM integration

---

## 11. Non-Functional Requirements

### 11.1 Performance

| Metric | Target |
|---|---|
| Discovery scan (500 resources) | < 2 minutes |
| Dashboard load time | < 3 seconds |
| API response time (95th percentile) | < 500ms |
| Failover initiation to first action | < 30 seconds |
| Agent heartbeat interval | 30 seconds |
| Metric collection interval | 60 seconds |

### 11.2 Availability

- Control plane: 99.9% uptime (leveraging Code Engine's built-in HA)
- Agents: Designed to operate autonomously during control plane outages. Agents continue executing in-progress replication policies and can initiate pre-configured emergency failover procedures.

### 11.3 Security

- All data encrypted at rest (IBM Cloud KMS) and in transit (TLS 1.3)
- Agent-to-control-plane communication via IBM Cloud private endpoints
- All API calls authenticated via IBM Cloud IAM tokens
- Audit logging of every operation via IBM Cloud Activity Tracker
- No customer data (volume contents) ever passes through the control plane — only metadata and orchestration commands
- SOC 2 Type II compliance target

### 11.4 Scalability

| Dimension | MVP Target | Full Product Target |
|---|---|---|
| VPCs per tenant | 10 | 100 |
| VSIs per tenant | 100 | 5,000 |
| Protection groups per tenant | 20 | 200 |
| Concurrent failover operations | 3 | 20 |
| Managed tenants per MSP | 10 | 500 |

---

## 12. Phased Delivery Roadmap

### Phase 1 — MVP (Months 1–4)

**Goal:** Deliver core DR orchestration for a single IBM Cloud account with Essential and Business tiers, using the application-centric onboarding flow.

**Scope:**
- IBM Cloud account connection and IAM setup wizard
- Application-centric onboarding wizard ("Name it, tier it, forget it")
- Automated VPC discovery with AI-assisted application grouping
- Essential and Business tier support (Cold and Warm) — agentless mode, no in-VPC agent required
- Tiered snapshot retention policies (Lesson 1: frequent recent, sparser historical)
- Snapshot scheduling and cross-region copy automation
- Basic VPC topology cloning (subnets, security groups, ACLs)
- One-click recovery workflow with progress narrative and parallel group execution (Lesson 6)
- Core post-recovery template library: DNS cutover, LB activation, Slack/email notification (Lesson 3)
- Business-language confidence dashboard (home screen with application cards)
- DR cost estimation per application (Lesson 2)
- Email-based alerting (business-language notifications)
- Provider interface architecture for future multi-cloud extensibility (Lesson 9)
- Database workload detection with BRS setup guidance (manual BRS configuration)

**Out of MVP scope:**
- Critical/Always On tiers, AI-assisted runbooks, MSP multi-tenancy, executive reporting, full topology cloning (LBs, VPNs), automated DR testing, third-party integrations, automated BRS integration, visual timeline scrubber, anomaly detection, Kubernetes DR

### Phase 2 — Production Ready (Months 5–8)

**Goal:** Full enterprise-grade DR with Critical tier, automated testing, BRS integration, comprehensive reporting, and competitor-proven features.

**Scope:**
- Critical tier support with DR Agent deployment (pre-provisioned stopped VSIs, DNS failover)
- Full VPC topology cloning (load balancers, VPN gateways, floating IPs, placement groups)
- Automated failover and failback workflows with confirmation gates
- Visual recovery timeline scrubber with annotated events for point-in-time selection (Lesson 4)
- Isolated sandbox DR testing with scheduling
- Full failover drill support
- Runbook engine with custom script hooks and reusable step library (Lesson 7)
- IBM Cloud Backup and Recovery (BRS) automated integration — connector provisioning, agent deployment, protection policy/group management, granular restore UI
- Executive confidence report with DR readiness score
- Full operational dashboard with all metrics (Layer 2 and Layer 3 views)
- DR cost advisor with optimization recommendations (Lesson 10)
- Slack and PagerDuty integrations
- Tag-based auto-assignment of resources to applications
- Drift detection and alerting
- Compliance reporting (PDF/DOCX export)
- File Storage cross-region replication management
- Basic IKS/ROKS cluster protection — config + persistent volume backup to COS (Lesson 11)

### Phase 3 — Scale & Intelligence (Months 9–12)

**Goal:** MSP multi-tenancy, AI-assisted operations, and continuous tier.

**Scope:**
- MSP multi-tenant architecture
- AI-assisted runbook generation (watsonx integration)
- Continuous tier framework (application-level replication orchestration)
- Anomaly detection on replication data — ransomware/encryption early warning (Lesson 5)
- Full application-aware Kubernetes/OpenShift DR with Velero integration (Lesson 11)
- Multi-cloud source provider implementations — AWS VPC, Azure VNet (Lesson 9)
- AI-powered DR cost optimization recommendations (Lesson 10)
- Terraform provider for DR Orchestrator
- ServiceNow integration
- Advanced analytics (failure prediction, cost optimization recommendations)
- White-labeled client reports for MSPs
- REST API v1 general availability
- Mobile-responsive status view

---

## 13. Success Metrics

| Metric | Target |
|---|---|
| Mean time to configure DR for a new VPC | < 30 minutes |
| DR test pass rate | > 95% |
| RPO compliance (% of time meeting RPO target) | > 99.5% |
| RTO achievement (actual vs. target during tests) | Within 120% of target |
| Customer NPS | > 50 |
| Unprotected resource alerts resolved within 7 days | > 90% |
| Monthly active users (per tenant) | > 3 |

---

## 14. Risks & Mitigations

| Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|
| IBM Cloud API rate limits constrain snapshot frequency | Cannot meet aggressive RPO targets | Medium | Implement intelligent scheduling that respects rate limits; work with IBM Cloud team on increased quotas for DR workloads |
| Cross-region snapshot copy latency exceeds expectations | Warm/Hot tier RPO targets missed | Medium | Monitor copy times and auto-adjust snapshot frequency; use fast restore snapshots; alert users when RPO is at risk |
| VPC topology cloning fails due to region-specific resource differences | DR environment cannot be provisioned | Low | Comprehensive pre-flight validation; maintain region capability matrix; fallback to closest-equivalent resources |
| Code Engine cold starts affect control plane responsiveness | Delayed failover initiation | Low | Keep minimum instance count > 0 for critical services; use Code Engine application (not job) for latency-sensitive endpoints |
| Customer reluctance to grant broad IAM permissions | Reduced functionality, incomplete protection | Medium | Principle of least privilege; detailed permission documentation; guided setup wizard; read-only mode for evaluation |

---

## 15. Open Questions

1. **Pricing model** — Subscription per protected VSI? Per protection group? Tiered by DR tier? Flat platform fee + usage?
2. **IBM Cloud partnership** — Opportunity to integrate into the IBM Cloud catalog as a first-party or endorsed third-party offering?
3. **Bare metal support** — IBM Cloud VPC bare metal servers have different snapshot/backup capabilities. Include in scope or defer?
4. **Kubernetes/OpenShift** — IBM Cloud Kubernetes Service (IKS) and Red Hat OpenShift on IBM Cloud run within VPCs. Should cluster-aware DR be in scope?
5. **Cross-account DR** — Should the product support DR between different IBM Cloud accounts (not just cross-region within one account)?
6. **Compliance certifications** — Which certifications should be pursued first (SOC 2, ISO 27001, FedRAMP)?

---

## 16. Appendix

### A. IBM Cloud VPC Resource API References

- [Block Storage Snapshots](https://cloud.ibm.com/docs/vpc?topic=vpc-snapshots-vpc-about)
- [Snapshot Consistency Groups](https://cloud.ibm.com/docs/vpc?topic=vpc-snapshots-vpc-create-consistency-groups)
- [Cross-Region Snapshot Copy](https://www.ibm.com/new/announcements/introducing-cross-region-snapshot-copy-for-ibm-cloud-block-storage-for-vpc)
- [File Storage Cross-Region Replication](https://www.ibm.com/products/tutorials/introducing-cross-region-replication-for-ibm-cloud-file-storage-for-vpc)
- [Backup for VPC](https://cloud.ibm.com/docs/vpc?topic=vpc-snapshots-vpc-manage)
- [VPC Terraform Provider](https://registry.terraform.io/providers/IBM-Cloud/ibm/latest/docs/resources/is_vpc)
- [Carbon Design System](https://carbondesignsystem.com/)
- [Carbon for IBM Products](https://github.com/carbon-design-system/ibm-products)
- [IBM Cloud Code Engine](https://cloud.ibm.com/docs/codeengine?topic=codeengine-about)
- [IBM Cloud Backup and Recovery](https://cloud.ibm.com/catalog/services/backup-and-recovery)
- [BRS Terraform: ibm_backup_recovery_protection_groups](https://registry.terraform.io/providers/IBM-Cloud/ibm/latest/docs/data-sources/backup_recovery_protection_groups)
- [BRS Documentation (GitHub)](https://github.com/ibm-cloud-docs/backup-recovery)

### B. Competitive Landscape — Detailed Analysis

#### B.1 Hyperscaler-Native DR Services

**AWS Elastic Disaster Recovery (DRS)** — The most mature cloud-native DR orchestration product. Continuous block-level replication with sub-second RPO and 5–20 minute RTO. Agent-based (installed on each source server). Replicates to a low-cost staging area — you only pay for full compute during drills or actual recovery. Key strengths: automated network replication (subnets, security groups, route tables, ACLs), post-launch actions via SSM, non-disruptive testing, point-in-time recovery for ransomware, failback support, and broad OS/database coverage (Oracle, MySQL, SQL Server, SAP). Recently added DoD IL4/IL5 authorization and source network security group replication. Limitation: AWS-only, no IBM Cloud support.

**Azure Site Recovery (ASR)** — Azure's equivalent. Continuous replication with 30-second frequency for Hyper-V, orchestrated recovery plans with multi-tier sequencing, Azure Automation runbook integration, and at-scale monitoring via Backup Center and Azure Business Continuity Center. Recent updates: high-churn support (100 MB/s per disk), shared disk support for SQL FCI and SAP ASCS clusters, Premium SSD v2 support. Ransomware recovery focus with isolated failover to clean replicas. Modernized experience replacing classic VMware/physical server protection (classic deprecated March 2026). Limitation: Azure-only, no IBM Cloud support.

**Google Cloud** — Notable gap: GCP has no native DR orchestration service equivalent to AWS DRS or ASR. Offers Backup and DR Service for backup/restore of Compute Engine VMs and databases, but actual DR orchestration is delegated to partners. JetStream for GCE (launched March 2025 on GCP Marketplace) provides agentless DR orchestration using GCP's Asynchronous Replication API with near-zero RTO. This partner-dependency model for DR is relevant context — IBM Cloud similarly lacks a native orchestration layer, which is the exact gap DR Orchestrator fills.

#### B.2 IBM Cloud DR Competitors

**Wanclouds VPC+ DRaaS** — The most direct competitor for IBM Cloud VPC DR. Available in IBM Cloud Catalog ($9.99/resource/year). Strengths: VPC topology backup and visualization, VM and IKS/OpenShift cluster backup to COS, on-demand restore across regions, cost optimization layer, multi-cloud support (AWS, GCP; Azure coming). Weaknesses relative to DR Orchestrator: primarily backup-and-restore rather than orchestrated DR (no continuous replication, no real-time RPO tracking, no automated failover with sequenced runbooks); resource-centric UX rather than application-centric; no confidence dashboards or business-language abstraction; no AI-assisted runbook generation; no BRS integration for application-consistent database backup.

**RackWare** — Strong IBM Cloud integration, also in IBM Cloud Catalog. Agentless design (no guest OS modifications), supports IBM Cloud VPC, bare metal, Classic, VMware, and OpenShift. Continuous replication with automated failover/failback, multi-cloud (can DR into IBM Cloud from AWS/Azure/GCP/on-prem and vice versa). SAP migration specialization. Weaknesses relative to DR Orchestrator: primarily a migration tool that added DR capabilities — the UX is infrastructure-centric and technical; no application-level abstraction; no confidence dashboards or business-language notifications; no BRS integration; no AI-assisted operations; stronger at cross-platform migration than application-aware DR orchestration.

**Zerto** — Industry-leading multi-cloud DR with continuous replication (near-zero RPO), journal-based recovery with any-point-in-time restore, and sophisticated orchestration. However, no native IBM Cloud VPC support — Zerto supports VMware-based environments on IBM Cloud (IC4V) but not VPC-native workloads (VSIs, Block Storage snapshots, VPC networking). This is a significant gap given IBM Cloud's strategic direction toward VPC.

**Veeam** — Comprehensive backup and DR for multi-cloud, strong VMware and Kubernetes support (Kasten by Veeam). Limited IBM Cloud VPC support — primarily covers IBM Cloud VMware Solutions rather than VPC-native resources. Recovery Orchestrator (Premium tier) provides plan-based DR orchestration but requires GCVE or VMware environments.

#### B.3 Competitive Differentiation Summary

| Capability | DR Orchestrator | AWS DRS | Azure ASR | Wanclouds | RackWare | Zerto |
|---|---|---|---|---|---|---|
| IBM Cloud VPC native | ✅ Purpose-built | ❌ | ❌ | ✅ | ✅ | ❌ (VMware only) |
| Application-centric UX | ✅ Business language | ❌ Server-centric | ❌ VM-centric | ❌ Resource-centric | ❌ Infra-centric | ⚠️ VPG-centric |
| Confidence dashboard | ✅ Score + natural language | ❌ | ❌ | ❌ | ❌ | ⚠️ Basic |
| Progressive disclosure (3-layer) | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| VPC topology cloning | ✅ Automated | ✅ Network replication | ⚠️ Via recovery plans | ✅ Topology backup | ⚠️ Limited | ❌ |
| AI-assisted runbooks | ✅ watsonx | ❌ | ❌ | ❌ | ❌ | ❌ |
| Dual-layer protection (snapshot + BRS) | ✅ | N/A | N/A | ❌ | ❌ | ❌ |
| Continuous replication | Phase 3 | ✅ Sub-second | ✅ 30-second | ❌ | ✅ | ✅ Near-zero |
| Non-disruptive testing | ✅ Sandbox + drills | ✅ | ✅ | ❌ | ✅ | ✅ |
| Kubernetes/OpenShift DR | Phase 3 | ❌ | ❌ | ✅ IKS/ROKS | ✅ | ⚠️ |
| Multi-cloud DR source | Phase 3 (MSP) | ✅ (into AWS) | ✅ (into Azure) | ✅ | ✅ | ✅ |
| IBM Cloud Catalog presence | Target | N/A | N/A | ✅ | ✅ | ❌ |
| Agentless | ❌ (VSI agent) | ❌ (agent) | ⚠️ (varies) | ✅ | ✅ | ❌ (agent) |

**DR Orchestrator's core differentiation:**

1. **Only application-centric DR product for IBM Cloud VPC** — Every competitor operates at the infrastructure level. DR Orchestrator is the only product where a non-technical IT manager can protect, test, and recover applications using business language without understanding cloud primitives.

2. **Dual-layer protection model** — The only product combining VPC snapshot-based infrastructure backup with BRS application-consistent database backup under a single orchestration umbrella and unified UX.

3. **AI-assisted operations** — No competitor offers watsonx-powered runbook generation, topology analysis, or natural language recovery plan creation.

4. **Carbon Design System integration** — Looks and feels like a native IBM Cloud product, reducing adoption friction for teams already working in the IBM Cloud console.

5. **Confidence-first reporting** — No competitor provides a DR readiness score with natural-language confidence statements. All competitors show technical metrics; none translate them into business impact language.

### C. Competitive Lessons — Features to Adopt

Analysis of competitor products reveals several proven features and patterns that DR Orchestrator should incorporate. Each lesson is mapped to a specific source, the feature we should build, how it surfaces in our business-language UX, and the target phase.

#### C.1 From AWS Elastic Disaster Recovery

**Lesson 1: Tiered point-in-time retention for ransomware recovery**

AWS DRS keeps recovery points at increasing intervals: every 10 minutes for the last hour, hourly for the last 24 hours, daily for the last 7 days (configurable up to 365 days). This enables "rewind" to just before a ransomware attack or data corruption event.

*What we should build:* Adopt tiered snapshot retention aligned to each protection tier. For Critical (Hot) applications: snapshots every 15 minutes for the last 4 hours, hourly for the last 48 hours, daily for the last 30 days. Retention depth configurable per application.

*Business-language UX:* During recovery, the user sees a visual timeline scrubber: "Choose when to recover from." The timeline is annotated with events: "Last known good state", "Backup completed", "Unusual activity detected." No snapshot IDs or timestamps — just a draggable slider over a timeline with human-readable labels.

*Phase:* Phase 2 (timeline scrubber UI), Phase 1 MVP (basic tiered retention in snapshot policy)

**Lesson 2: Cost-efficient staging area**

AWS charges for full compute only during drills or actual recovery. The staging area uses lightweight replication servers and affordable storage. This makes continuous replication cost-effective.

*What we should build:* A "DR cost mode" for each tier that clearly communicates what's running and what costs money. For Hot tier: verify that IBM Cloud's stopped-VSI billing model (storage charged, compute not charged) provides meaningful savings. Implement automatic VSI stop/start to minimize idle compute. For Warm tier: ensure no pre-provisioned compute is running.

*Business-language UX:* Each application card shows estimated monthly DR cost: "Protecting your Online Store costs approximately $127/month." The cost advisor suggests savings: "Switch to Business tier to save $89/month — recovery takes 90 minutes instead of 18 minutes."

*Phase:* Phase 1 MVP (cost estimation), Phase 2 (cost advisor with optimization suggestions)

**Lesson 3: Post-recovery automation template library**

AWS provides SSM documents for common post-failover tasks: install agents, configure software, update DNS, join Active Directory domains.

*What we should build:* A curated library of pre-built recovery action templates for IBM Cloud — not empty hooks, but ready-to-use steps with sensible defaults. Examples: "Update IBM Cloud DNS records", "Activate load balancer backend pool", "Send Slack notification", "Run database health check", "Warm application cache", "Verify SSL certificate."

*Business-language UX:* During onboarding or runbook setup: "After your app recovers, what should happen?" with toggleable cards: "Route traffic to recovery site" ✓, "Notify your team on Slack" ✓, "Verify the app is healthy" ✓. No scripting required for common scenarios.

*Phase:* Phase 1 MVP (core templates: DNS, LB, notification), Phase 2 (full library with custom templates)

#### C.2 From Zerto

**Lesson 4: Journal-style visual timeline for recovery point selection**

Zerto's journal-based recovery provides a visual "rewind" interface where users scrub through thousands of recovery points with seconds-level granularity. It's the most intuitive recovery point selection UX in the industry.

*What we should build:* A visual recovery timeline that combines our tiered snapshot points into a single, scrubable interface. The timeline shows snapshot points as dots, with denser clustering for more recent snapshots. Annotated with detected events (backup completions, anomalous activity, configuration changes). While we can't match Zerto's seconds-level granularity (we're snapshot-based, not journal-based), we can provide a far better UX than a dropdown list of snapshot timestamps.

*Business-language UX:* "Choose when to recover from" with a visual timeline. Hover over any point to see: "Tuesday 2:15 PM — all systems healthy, data complete." Abnormal periods highlighted in amber: "Wednesday 9:30 AM — unusual data changes detected." The most recent clean recovery point is pre-selected and labeled "Recommended."

*Phase:* Phase 2

**Lesson 5: Anomaly detection on replication data**

Zerto detects ransomware encryption patterns in the replication stream in real time. This turns the DR system into an early warning system, not just a recovery tool.

*What we should build:* Monitor snapshot change rates and block-level entropy via the DR Agent. A sudden spike in block changes or entropy increase often indicates ransomware encrypting files. Alert the user before the next snapshot captures encrypted data, preserving clean recovery points.

*Business-language UX:* "⚠️ **Online Store** — We noticed unusual activity. Data on your database server is changing much faster than normal (10x typical rate). This could indicate a security issue. Your last clean backup was 12 minutes ago. We recommend investigating before the next backup runs."

*Phase:* Phase 3 (requires DR Agent enhancement and baseline establishment)

#### C.3 From Azure Site Recovery

**Lesson 6: Parallel execution within recovery groups**

ASR organizes machines into ordered groups. Machines within a group fail over in parallel; groups execute sequentially. This significantly reduces RTO for multi-tier applications.

*What we should build:* Enhance our runbook engine so that recovery steps within the same application tier execute in parallel. For example, all 3 web servers start simultaneously, but only after the database tier has completed. The AI-assisted runbook generator should automatically identify parallelizable steps.

*Business-language UX:* In the recovery progress narrative, parallel steps appear as a group: "Starting your 3 web servers..." (with individual progress bars) rather than sequential "Starting web-01... Starting web-02... Starting web-03..." The user sees the tier completing as a unit.

*Phase:* Phase 1 MVP (basic group parallelism), Phase 2 (AI-optimized parallelization)

**Lesson 7: Pre-built runbook library with reusable variables**

Azure provides sample automation runbooks for common tasks (attach NSG, configure LB, failover SQL Always On). Runbooks use external variables so the same script works across multiple recovery plans.

*What we should build:* A community-style runbook step library with IBM Cloud-specific templates. Steps are parameterized (e.g., "Update DNS record" takes zone ID and record name as inputs). The AI assistant can compose multi-step runbooks by selecting and configuring library steps based on the application's topology.

*Business-language UX:* "Your recovery plan has 6 steps. [View plan]" expands to show plain-language steps. "Edit plan" opens a drag-and-drop builder where steps are cards from the library. No code required for standard recovery flows.

*Phase:* Phase 2

#### C.4 From RackWare

**Lesson 8: Agentless option for basic protection**

RackWare's agentless architecture eliminates deployment friction. While our agent provides critical capabilities (application hooks, health checks, BRS coordination), requiring an agent for basic snapshot orchestration adds adoption friction.

*What we should build:* A two-mode architecture. **Agentless mode** (basic): orchestrates snapshots, cross-region copies, and topology cloning entirely via IBM Cloud APIs from the control plane. No in-VPC agent required. Suitable for Essential and Business tiers. **Agent mode** (advanced): deploys DR Agent for application-level hooks, health checks, BRS coordination, bandwidth monitoring, and anomaly detection. Required for Critical and Always On tiers, and for any application using BRS integration or custom pre/post hooks.

*Business-language UX:* During onboarding, the system determines whether an agent is needed based on the selected tier and detected workloads. For Essential/Business: "Your HR Portal is protected — no additional setup needed." For Critical with databases: "To protect your Online Store at the Critical level, we need to install a small helper on your servers. This takes about 2 minutes. [Install now]"

*Phase:* Phase 1 MVP (agentless for Essential/Business), Phase 2 (agent required for Critical with graceful upgrade path)

**Lesson 9: Architecture for multi-cloud extensibility**

RackWare supports any-to-any cloud DR. While we're IBM Cloud-focused, our architecture should not preclude multi-cloud sources in the future.

*What we should build:* Design the discovery, topology representation, and replication management modules with a **provider interface pattern**. The IBM Cloud VPC provider is the first implementation, but the interfaces should be clean enough that an AWS VPC provider or Azure VNet provider could be plugged in for Phase 3+ MSP scenarios (protect workloads running on other clouds, recover them to IBM Cloud).

*Phase:* Phase 1 MVP (provider interface architecture), Phase 3 (additional provider implementations)

#### C.5 From Wanclouds

**Lesson 10: DR cost optimization advisor**

Wanclouds bundles cost optimization with DR — right-sizing VMs, identifying idle resources, recommending reserved instances. DR customers are already cost-conscious because they're paying for infrastructure that (hopefully) never handles production traffic.

*What we should build:* A **DR cost advisor** integrated into the reporting dashboard. Analyzes the DR environment and suggests optimizations: right-size stopped Hot-tier VSIs (a stopped cx2-32x64 costs more in storage than a cx2-16x32 that would perform equally well for DR), adjust snapshot retention to balance cost vs. recovery point granularity, identify snapshots of deleted or decommissioned resources still consuming storage, recommend tier adjustments where applications are over-protected relative to their business criticality.

*Business-language UX:* Monthly cost summary email: "Your DR protection costs $2,847/month across 6 applications. We found 3 ways to save $412/month without reducing your recovery capability." Each suggestion is a plain-language card with a one-click "Apply" action.

*Phase:* Phase 2 (basic cost reporting), Phase 3 (AI-powered optimization recommendations)

**Lesson 11: Kubernetes/OpenShift cluster-aware DR**

Wanclouds supports IKS and ROKS cluster backup to COS, including cluster configuration, persistent volumes, and workload definitions.

*What we should build:* Given IBM Cloud's strategic investment in Red Hat OpenShift, basic IKS/ROKS protection should be considered for Phase 2 rather than Phase 3. At minimum: backup cluster configuration (namespaces, deployments, services, configmaps, secrets) to COS, backup persistent volumes via VPC snapshot integration, and restore to a new cluster in the DR region. Full application-aware Kubernetes DR (with Velero or similar) deferred to Phase 3.

*Phase:* Phase 2 (basic cluster config + PV backup), Phase 3 (full application-aware K8s DR)

#### C.6 Summary: Feature Adoption Roadmap

| Lesson | Source | Feature | Phase |
|---|---|---|---|
| 1 | AWS DRS | Tiered point-in-time retention | Phase 1 (policy) / Phase 2 (timeline UI) |
| 2 | AWS DRS | Cost-efficient staging + DR cost mode | Phase 1 (estimation) / Phase 2 (advisor) |
| 3 | AWS DRS | Post-recovery template library | Phase 1 (core) / Phase 2 (full library) |
| 4 | Zerto | Visual recovery timeline scrubber | Phase 2 |
| 5 | Zerto | Anomaly detection on replication data | Phase 3 |
| 6 | Azure ASR | Parallel execution within recovery groups | Phase 1 |
| 7 | Azure ASR | Reusable runbook step library | Phase 2 |
| 8 | RackWare | Agentless mode for basic tiers | Phase 1 |
| 9 | RackWare | Provider interface for multi-cloud extensibility | Phase 1 (architecture) |
| 10 | Wanclouds | DR cost optimization advisor | Phase 2 / Phase 3 |
| 11 | Wanclouds | Kubernetes/OpenShift cluster DR | Phase 2 (basic) / Phase 3 (full) |
