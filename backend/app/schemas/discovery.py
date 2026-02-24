from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel

from app.schemas.resource import ResourceResponse


class ScanStatus(StrEnum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class DiscoveryScanRequest(BaseModel):
    account_id: UUID
    region: str
    vpc_id: str | None = None


class DiscoveryScanResponse(BaseModel):
    scan_id: str
    status: str
    account_id: UUID | None = None
    resources_found: int
    resources: list[ResourceResponse]
