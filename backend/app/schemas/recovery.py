from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.schemas.common import RecoveryStatus


class RecoveryRequest(BaseModel):
    application_id: UUID
    event_type: str  # failover, failback, test
    target_region: str
    initiated_by: UUID | None = None


class RecoveryResponse(BaseModel):
    id: UUID
    application_id: UUID
    event_type: str
    status: RecoveryStatus
    progress_pct: int
    narrative: str
    error_message: str | None
    created_at: datetime | str | None = None

    model_config = {"from_attributes": True}


class RecoveryListResponse(BaseModel):
    items: list[RecoveryResponse]
    total: int


class TimelineEntry(BaseModel):
    timestamp: str | None
    event_type: str
    label: str
    resource_name: str
    snapshot_id: str | None
    annotation: str | None = None


class TimelineResponse(BaseModel):
    items: list[TimelineEntry]
    total: int
