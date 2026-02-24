"""Pydantic schemas for Terraform execution API endpoints."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class TerraformExecutionResponse(BaseModel):
    """Response schema for a single Terraform execution."""

    id: UUID
    application_id: UUID | None
    execution_type: str
    status: str
    plan_json: str | None
    state_json: str | None
    output_json: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TerraformExecutionSummary(BaseModel):
    """Lightweight response for list views (excludes large JSON fields)."""

    id: UUID
    application_id: UUID | None
    execution_type: str
    status: str
    error_message: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TerraformExecutionListResponse(BaseModel):
    """Paginated list of Terraform executions."""

    items: list[TerraformExecutionSummary]
    total: int
    page: int
    page_size: int


class TerraformDestroyResponse(BaseModel):
    """Response after triggering a destroy operation."""

    id: UUID
    status: str
    message: str
