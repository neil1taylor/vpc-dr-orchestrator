from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class IntegrationCreate(BaseModel):
    account_id: UUID
    integration_type: str  # slack, pagerduty, webhook
    config_json: str  # JSON string with type-specific config
    name: str


class IntegrationResponse(BaseModel):
    id: UUID
    account_id: UUID
    integration_type: str
    config_json: str
    status: str
    name: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class NotificationRuleCreate(BaseModel):
    account_id: UUID
    event_types_json: str  # JSON array of event types
    severity_filter: str | None = None
    enabled: bool = True


class NotificationRuleResponse(BaseModel):
    id: UUID
    account_id: UUID
    integration_id: UUID
    event_types_json: str
    severity_filter: str | None
    enabled: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class IntegrationTestRequest(BaseModel):
    """Optional payload for testing an integration (e.g. override channel)."""

    message: str = "Test notification from DR Orchestrator"


class IntegrationTestResponse(BaseModel):
    status: str  # success, failed
    message: str
