# =============================================================================
# IBM Cloud DR Orchestrator - Outputs
# =============================================================================
# Exposed values for downstream consumption (CI/CD, other Terraform modules,
# or manual reference).
# =============================================================================

output "backend_url" {
  description = "Public URL of the DR Orchestrator backend API (Code Engine)"
  value       = ibm_code_engine_app.backend.endpoint
}

output "frontend_url" {
  description = "Public URL of the DR Orchestrator frontend (Code Engine)"
  value       = ibm_code_engine_app.frontend.endpoint
}

output "database_connection_string" {
  description = "PostgreSQL connection string (private endpoint)"
  value       = ibm_database.postgres.connectionstrings[0]["composed"]
  sensitive   = true
}

output "cos_bucket_name" {
  description = "Name of the Cloud Object Storage bucket for artifacts"
  value       = ibm_cos_bucket.artifacts.bucket_name
}
