from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class APIKeyCreate(BaseModel):
    tenant_id: UUID
    name: str
    scopes: list[str] = []
    expires_at: datetime | None = None


class APIKeyResponse(BaseModel):
    id: str
    tenant_id: str
    name: str
    key_prefix: str
    scopes: list[str]
    expires_at: str | None
    last_used_at: str | None = None
    status: str
    created_at: str | None


class APIKeyCreateResponse(APIKeyResponse):
    """Returned only at key creation time — includes the plaintext key."""

    raw_key: str
