# =============================================================================
# IBM Cloud DR Orchestrator - Code Engine Secrets
# =============================================================================
# Secrets are injected into the backend application at runtime. They store
# sensitive credentials that should never appear in environment variables
# or container images.
# =============================================================================

# -----------------------------------------------------------------------------
# Database Credentials Secret
# -----------------------------------------------------------------------------
# Stores the PostgreSQL connection string so the backend can connect to the
# state database over the private endpoint.
resource "ibm_code_engine_secret" "db_credentials" {
  project_id = ibm_code_engine_project.dr_project.project_id
  name       = "${var.project_prefix}-db-credentials"
  format     = "generic"

  data = {
    DATABASE_URL  = ibm_database.postgres.connectionstrings[0]["composed"]
    DATABASE_HOST = ibm_database.postgres.connectionstrings[0]["hosts.0.hostname"]
    DATABASE_PORT = tostring(ibm_database.postgres.connectionstrings[0]["hosts.0.port"])
    DATABASE_NAME = ibm_database.postgres.connectionstrings[0]["database"]
  }
}

# -----------------------------------------------------------------------------
# IBM Cloud API Key Secret
# -----------------------------------------------------------------------------
# The backend needs an API key to authenticate against IBM Cloud APIs for
# VPC discovery, snapshot management, and other control plane operations.
resource "ibm_code_engine_secret" "api_key" {
  project_id = ibm_code_engine_project.dr_project.project_id
  name       = "${var.project_prefix}-api-key"
  format     = "generic"

  data = {
    IBMCLOUD_API_KEY = var.ibm_cloud_api_key
  }
}
