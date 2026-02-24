# =============================================================================
# IBM Cloud DR Orchestrator - Main Terraform Configuration
# =============================================================================
# This file configures the IBM Cloud provider and Terraform settings for the
# VPC DR Orchestrator control plane infrastructure.
# =============================================================================

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    ibm = {
      source  = "IBM-Cloud/ibm"
      version = ">= 1.66.0"
    }
  }

  # Local backend for initial development; migrate to COS backend for production
  backend "local" {
    path = "terraform.tfstate"
  }
}

# -----------------------------------------------------------------------------
# IBM Cloud Provider
# -----------------------------------------------------------------------------
provider "ibm" {
  ibmcloud_api_key = var.ibm_cloud_api_key
  region           = var.region
}

# -----------------------------------------------------------------------------
# Resource Group Data Source
# -----------------------------------------------------------------------------
# Look up the existing resource group by name so other resources can reference it.
data "ibm_resource_group" "dr_rg" {
  name = var.resource_group
}
