from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class DRTier(StrEnum):
    ESSENTIAL = "essential"
    BUSINESS = "business"
    CRITICAL = "critical"
    ALWAYS_ON = "always_on"


class RecoveryStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class PaginatedResponse(BaseModel):
    items: list[Any]
    total: int
    page: int
    page_size: int


class MessageResponse(BaseModel):
    message: str


class IDResponse(BaseModel):
    id: UUID
