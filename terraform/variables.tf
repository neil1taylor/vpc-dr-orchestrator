# =============================================================================
# IBM Cloud DR Orchestrator - Input Variables
# =============================================================================
# All configurable parameters for the DR Orchestrator infrastructure.
# Provide values via terraform.tfvars or environment variables (TF_VAR_*).
# =============================================================================

# -----------------------------------------------------------------------------
# Authentication
# -----------------------------------------------------------------------------
variable "ibm_cloud_api_key" {
  description = "IBM Cloud API key for provider authentication"
  type        = string
  sensitive   = true
}

# -----------------------------------------------------------------------------
# Region & Resource Group
# -----------------------------------------------------------------------------
variable "region" {
  description = "IBM Cloud region for all resources"
  type        = string
  default     = "us-south"
}

variable "resource_group" {
  description = "Name of the IBM Cloud resource group to deploy into"
  type        = string
}

# -----------------------------------------------------------------------------
# Naming
# -----------------------------------------------------------------------------
variable "project_prefix" {
  description = "Prefix applied to all resource names for identification"
  type        = string
  default     = "vpc-dr"
}

# -----------------------------------------------------------------------------
# Database
# -----------------------------------------------------------------------------
variable "postgres_plan" {
  description = "IBM Cloud Databases for PostgreSQL service plan"
  type        = string
  default     = "standard"
}

# -----------------------------------------------------------------------------
# Code Engine
# -----------------------------------------------------------------------------
variable "code_engine_project_name" {
  description = "Name for the IBM Cloud Code Engine project"
  type        = string
}
