# =============================================================================
# IBM Cloud DR Orchestrator - IAM Configuration
# =============================================================================
# Service IDs and policies that grant the backend application the minimum
# privileges needed to discover VPC resources, manage snapshots, and
# orchestrate DR workflows.
# =============================================================================

# -----------------------------------------------------------------------------
# Service ID for the Backend Application
# -----------------------------------------------------------------------------
resource "ibm_iam_service_id" "backend" {
  name        = "${var.project_prefix}-backend-svc"
  description = "Service identity for the DR Orchestrator backend (Code Engine)"
}

# -----------------------------------------------------------------------------
# IAM Policy: VPC Infrastructure — Reader + Operator
# -----------------------------------------------------------------------------
# Allows the backend to discover and inspect VPC resources (subnets, VSIs,
# security groups, load balancers, VPNs) and to manage snapshots.
resource "ibm_iam_service_policy" "vpc_access" {
  iam_service_id = ibm_iam_service_id.backend.id
  roles          = ["Viewer", "Operator"]

  resources {
    service = "is"
  }
}

# -----------------------------------------------------------------------------
# IAM Policy: Cloud Object Storage — Writer
# -----------------------------------------------------------------------------
# Allows the backend to read/write artifacts, reports, and configuration
# exports to the COS bucket.
resource "ibm_iam_service_policy" "cos_access" {
  iam_service_id = ibm_iam_service_id.backend.id
  roles          = ["Writer", "Reader"]

  resources {
    service              = "cloud-object-storage"
    resource_instance_id = ibm_resource_instance.cos.id
  }
}

# -----------------------------------------------------------------------------
# IAM Policy: Databases for PostgreSQL — Operator
# -----------------------------------------------------------------------------
# Allows the backend to connect to the PostgreSQL instance.
resource "ibm_iam_service_policy" "db_access" {
  iam_service_id = ibm_iam_service_id.backend.id
  roles          = ["Operator"]

  resources {
    service              = "databases-for-postgresql"
    resource_instance_id = ibm_database.postgres.id
  }
}

# -----------------------------------------------------------------------------
# IAM Policy: Code Engine — Reader
# -----------------------------------------------------------------------------
# Allows the backend to introspect its own Code Engine project (e.g., for
# health checks and scaling information).
resource "ibm_iam_service_policy" "ce_access" {
  iam_service_id = ibm_iam_service_id.backend.id
  roles          = ["Reader"]

  resources {
    service              = "codeengine"
    resource_instance_id = ibm_code_engine_project.dr_project.project_id
  }
}

# -----------------------------------------------------------------------------
# IAM Policy: DNS Services — Manager
# -----------------------------------------------------------------------------
# Required for topology cloning: the backend must create/update DNS records
# during failover to re-point application endpoints.
resource "ibm_iam_service_policy" "dns_access" {
  iam_service_id = ibm_iam_service_id.backend.id
  roles          = ["Manager"]

  resources {
    service = "dns-svcs"
  }
}
