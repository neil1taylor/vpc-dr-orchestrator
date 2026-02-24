from uuid import UUID

from pydantic import BaseModel

from app.schemas.common import DRTier


class ApplicationCreate(BaseModel):
    name: str
    description: str = ""
    tier: DRTier
    source_region: str
    target_region: str
    account_id: UUID


class ApplicationUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    tier: DRTier | None = None
    target_region: str | None = None


class ResourceAssignRequest(BaseModel):
    resource_ids: list[UUID]


class ApplicationResponse(BaseModel):
    id: UUID
    name: str
    description: str
    tier: DRTier
    status: str
    source_region: str
    target_region: str
    account_id: UUID
    confidence_score: int

    model_config = {"from_attributes": True}
