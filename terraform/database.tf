# =============================================================================
# IBM Cloud DR Orchestrator - Database (PostgreSQL)
# =============================================================================
# IBM Cloud Databases for PostgreSQL stores orchestrator state: protection
# groups, replication schedules, recovery plans, audit logs, and confidence
# score history.
# =============================================================================

resource "ibm_database" "postgres" {
  name              = "${var.project_prefix}-postgres"
  service           = "databases-for-postgresql"
  plan              = var.postgres_plan
  location          = var.region
  resource_group_id = data.ibm_resource_group.dr_rg.id

  # Use private endpoints only — the control plane on Code Engine connects
  # over the IBM Cloud private backbone.
  service_endpoints = "private"

  # Initial resource allocation — adjust based on workload after MVP
  group {
    group_id = "member"

    memory {
      allocation_mb = 4096
    }

    disk {
      allocation_mb = 10240
    }

    cpu {
      allocation_count = 2
    }
  }

  # Automatic minor version upgrades
  auto_scaling {
    disk {
      capacity_enabled             = true
      free_space_less_than_percent = 15
      io_above_percent             = 85
      io_over_period               = "15m"
      io_enabled                   = true
      rate_increase_percent        = 15
      rate_limit_mb_per_member     = 3670016
      rate_period_seconds          = 900
      rate_units                   = "mb"
    }
  }

  tags = [
    "project:${var.project_prefix}",
    "component:database",
    "managed-by:terraform",
  ]
}
