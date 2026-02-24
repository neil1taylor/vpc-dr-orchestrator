# =============================================================================
# IBM Cloud DR Orchestrator - Code Engine Resources
# =============================================================================
# The control plane runs on IBM Cloud Code Engine (serverless). This file
# defines the project, backend API application, and frontend application.
# =============================================================================

# -----------------------------------------------------------------------------
# Code Engine Project
# -----------------------------------------------------------------------------
resource "ibm_code_engine_project" "dr_project" {
  name              = var.code_engine_project_name
  resource_group_id = data.ibm_resource_group.dr_rg.id
}

# -----------------------------------------------------------------------------
# Backend API Application
# -----------------------------------------------------------------------------
# Hosts the control plane services: Discovery, Replication Manager,
# Failover Controller, Topology Cloner, Runbook Engine, and AI Assist.
resource "ibm_code_engine_app" "backend" {
  project_id = ibm_code_engine_project.dr_project.project_id
  name       = "${var.project_prefix}-backend"

  # Container image — update after building and pushing to IBM Container Registry
  image_reference = "icr.io/${var.project_prefix}/backend:latest"

  image_port = 8080

  scale_min_instances     = 1
  scale_max_instances     = 5
  scale_cpu_limit         = "1"
  scale_memory_limit      = "4G"

  # Environment variables injected at runtime
  run_env_variables {
    type  = "literal"
    name  = "PORT"
    value = "8080"
  }

  run_env_variables {
    type  = "literal"
    name  = "NODE_ENV"
    value = "production"
  }

  run_env_variables {
    type  = "literal"
    name  = "REGION"
    value = var.region
  }
}

# -----------------------------------------------------------------------------
# Frontend Application
# -----------------------------------------------------------------------------
# React + IBM Carbon Design System (Carbon 11). Serves the DR Orchestrator UI
# with business, architecture, and infrastructure views.
resource "ibm_code_engine_app" "frontend" {
  project_id = ibm_code_engine_project.dr_project.project_id
  name       = "${var.project_prefix}-frontend"

  # Container image — update after building and pushing to IBM Container Registry
  image_reference = "icr.io/${var.project_prefix}/frontend:latest"

  image_port = 8080

  scale_min_instances     = 1
  scale_max_instances     = 3
  scale_cpu_limit         = "0.5"
  scale_memory_limit      = "2G"

  run_env_variables {
    type  = "literal"
    name  = "PORT"
    value = "8080"
  }

  run_env_variables {
    type  = "literal"
    name  = "BACKEND_URL"
    value = ibm_code_engine_app.backend.endpoint
  }
}
