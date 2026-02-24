from uuid import UUID

from pydantic import BaseModel


class CreateScheduleRequest(BaseModel):
    application_id: UUID


class CreateScheduleResponse(BaseModel):
    id: UUID
    application_id: UUID
    status: str
    rpo_target_hours: float
    snapshot_interval_hours: float
    last_snapshot_at: str | None
    next_snapshot_at: str | None
    target_region: str

    model_config = {"from_attributes": True}


class TakeSnapshotRequest(BaseModel):
    application_id: UUID


class SnapshotResponse(BaseModel):
    id: UUID
    resource_id: UUID
    snapshot_crn: str
    status: str
    region: str
    size_gb: int
    captured_at: str | None
    copied_to_region: str | None

    model_config = {"from_attributes": True}


class ReplicationStatusResponse(BaseModel):
    application_id: str
    application_name: str
    status: str
    last_snapshot_at: str | None
    next_snapshot_at: str | None
    rpo_target_hours: float
    rpo_actual_hours: float | None
