from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel


class TenantType(StrEnum):
    DIRECT = "direct"
    MSP_PARENT = "msp_parent"
    MSP_CHILD = "msp_child"


class TenantStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    DELETED = "deleted"


class TenantCreate(BaseModel):
    name: str
    slug: str
    tenant_type: TenantType
    parent_id: UUID | None = None
    max_applications: int | None = None
    max_accounts: int | None = None


class TenantUpdate(BaseModel):
    name: str | None = None
    settings_json: str | None = None
    max_applications: int | None = None
    max_accounts: int | None = None


class TenantResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    tenant_type: str
    parent_id: UUID | None
    settings_json: str
    max_applications: int | None
    max_accounts: int | None
    status: str
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class TenantStatsResponse(BaseModel):
    tenant_id: str
    applications: int
    accounts: int
    resources: int


class QuotaCheckResponse(BaseModel):
    allowed: bool
    current: int
    limit: int | None
    reason: str | None = None
