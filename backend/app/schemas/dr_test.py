from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class DRTestResponse(BaseModel):
    id: UUID
    application_id: UUID
    test_type: str
    status: str
    sandbox_vpc_id: str | None
    target_region: str
    results_json: str
    rto_actual_seconds: int | None
    rpo_actual_seconds: int | None
    started_at: datetime | None
    completed_at: datetime | None
    auto_teardown: bool
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class TestScheduleCreate(BaseModel):
    schedule_type: str  # weekly, monthly, quarterly
    test_type: str = "sandbox"


class TestScheduleResponse(BaseModel):
    id: UUID
    application_id: UUID
    schedule_type: str
    test_type: str
    next_run_at: datetime | None
    last_run_at: datetime | None
    enabled: bool
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}
