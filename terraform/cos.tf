# =============================================================================
# IBM Cloud DR Orchestrator - Cloud Object Storage
# =============================================================================
# COS stores configuration exports, compliance reports, topology diagrams,
# runbook artifacts, and Terraform state files for cloned VPC environments.
# =============================================================================

# -----------------------------------------------------------------------------
# COS Instance
# -----------------------------------------------------------------------------
resource "ibm_resource_instance" "cos" {
  name              = "${var.project_prefix}-cos"
  service           = "cloud-object-storage"
  plan              = "standard"
  location          = "global"
  resource_group_id = data.ibm_resource_group.dr_rg.id

  tags = [
    "project:${var.project_prefix}",
    "component:object-storage",
    "managed-by:terraform",
  ]
}

# -----------------------------------------------------------------------------
# Artifacts Bucket
# -----------------------------------------------------------------------------
# Regional bucket co-located with the control plane for low-latency access.
resource "ibm_cos_bucket" "artifacts" {
  bucket_name          = "${var.project_prefix}-artifacts-${var.region}"
  resource_instance_id = ibm_resource_instance.cos.id
  region_location      = var.region
  storage_class        = "smart"

  # Expire incomplete multipart uploads after 7 days
  abort_incomplete_multipart_upload_days {
    days_after_initiation = 7
  }

  # Retain artifacts for at least 90 days (compliance / audit trail)
  expire_rule {
    enable = false
    days   = 365
  }

  # Enable versioning for recovery of accidentally overwritten artifacts
  object_versioning {
    enable = true
  }
}
