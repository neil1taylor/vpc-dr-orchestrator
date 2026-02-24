"""API key management endpoints — create, list, revoke keys for REST API v1 GA."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.api_key import APIKeyCreate, APIKeyCreateResponse, APIKeyResponse
from app.schemas.common import MessageResponse
from app.services.api_key_manager import APIKeyManagerService

router = APIRouter(prefix="/api-keys", tags=["api-keys"])
key_manager = APIKeyManagerService()


@router.post("", response_model=APIKeyCreateResponse, status_code=201)
async def create_api_key(
    payload: APIKeyCreate,
    db: AsyncSession = Depends(get_db),
):
    """Create a new API key.

    The plaintext key is returned only in this response. It cannot be
    retrieved again — store it securely.
    """
    result = await key_manager.create_key(
        tenant_id=payload.tenant_id,
        name=payload.name,
        scopes=payload.scopes,
        expires_at=payload.expires_at,
        db=db,
    )
    return APIKeyCreateResponse(**result)


@router.get("", response_model=list[APIKeyResponse])
async def list_api_keys(
    tenant_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """List API keys for a tenant. Raw keys are never shown."""
    keys = await key_manager.list_keys(tenant_id, db)
    return [APIKeyResponse(**k) for k in keys]


@router.post("/{key_id}/revoke", response_model=MessageResponse)
async def revoke_api_key(
    key_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Revoke an API key. This is irreversible."""
    result = await key_manager.revoke_key(key_id, db)
    if not result:
        raise HTTPException(status_code=404, detail="API key not found")
    return MessageResponse(message="API key revoked")
