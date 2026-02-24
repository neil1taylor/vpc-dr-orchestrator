"""API key manager service — creation, validation, and lifecycle for API keys."""

import hashlib
import json
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.api_key import APIKey


class APIKeyManagerService:
    """Manages API key lifecycle for the REST API v1 GA."""

    @staticmethod
    def _hash_key(raw_key: str) -> str:
        """Hash a raw API key using SHA-256."""
        return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

    @staticmethod
    def _generate_raw_key() -> str:
        """Generate a new raw API key (UUID-based, prefixed with 'drk_')."""
        return f"drk_{uuid.uuid4().hex}{uuid.uuid4().hex[:16]}"

    async def create_key(
        self,
        tenant_id: uuid.UUID,
        name: str,
        scopes: list[str],
        expires_at: datetime | None,
        db: AsyncSession,
    ) -> dict:
        """Create a new API key.

        Generates a unique key, stores its hash, and returns the plaintext
        key exactly once. The plaintext key cannot be retrieved after creation.

        Parameters
        ----------
        tenant_id:
            The tenant this key belongs to.
        name:
            Human-readable name for the key.
        scopes:
            List of scope strings (e.g. ["read:applications", "write:recovery"]).
        expires_at:
            Optional expiry timestamp. None means the key never expires.
        db:
            Async database session.

        Returns
        -------
        dict
            Contains the key record fields plus 'raw_key' (shown only once).
        """
        raw_key = self._generate_raw_key()
        key_hash = self._hash_key(raw_key)
        key_prefix = raw_key[:8]

        api_key = APIKey(
            tenant_id=tenant_id,
            name=name,
            key_hash=key_hash,
            key_prefix=key_prefix,
            scopes=json.dumps(scopes),
            expires_at=expires_at,
            status="active",
        )
        db.add(api_key)
        await db.commit()
        await db.refresh(api_key)

        return {
            "id": str(api_key.id),
            "tenant_id": str(api_key.tenant_id),
            "name": api_key.name,
            "key_prefix": api_key.key_prefix,
            "scopes": scopes,
            "expires_at": api_key.expires_at.isoformat() if api_key.expires_at else None,
            "status": api_key.status,
            "created_at": api_key.created_at.isoformat() if api_key.created_at else None,
            "raw_key": raw_key,  # Only returned at creation time
        }

    async def validate_key(
        self,
        raw_key: str,
        db: AsyncSession,
    ) -> APIKey | None:
        """Validate a raw API key.

        Hashes the provided key and looks it up. Returns the APIKey record
        if valid, or None if the key is invalid, expired, or revoked.
        Also updates last_used_at on successful validation.
        """
        key_hash = self._hash_key(raw_key)

        result = await db.execute(
            select(APIKey).where(
                APIKey.key_hash == key_hash,
                APIKey.status == "active",
            )
        )
        api_key = result.scalar_one_or_none()

        if not api_key:
            return None

        # Check expiry
        if api_key.expires_at and api_key.expires_at < datetime.now(UTC):
            return None

        # Update last_used_at
        api_key.last_used_at = datetime.now(UTC)
        await db.commit()

        return api_key

    async def revoke_key(
        self,
        key_id: uuid.UUID,
        db: AsyncSession,
    ) -> APIKey | None:
        """Revoke an API key.

        Returns the updated key record, or None if not found.
        """
        result = await db.execute(
            select(APIKey).where(APIKey.id == key_id)
        )
        api_key = result.scalar_one_or_none()

        if not api_key:
            return None

        api_key.status = "revoked"
        await db.commit()
        await db.refresh(api_key)
        return api_key

    async def list_keys(
        self,
        tenant_id: uuid.UUID,
        db: AsyncSession,
    ) -> list[dict]:
        """List API keys for a tenant.

        Returns key metadata only — the raw key is never shown after creation.
        """
        result = await db.execute(
            select(APIKey)
            .where(APIKey.tenant_id == tenant_id)
            .order_by(APIKey.created_at.desc())
        )
        keys = result.scalars().all()

        return [
            {
                "id": str(k.id),
                "tenant_id": str(k.tenant_id),
                "name": k.name,
                "key_prefix": k.key_prefix,
                "scopes": json.loads(k.scopes) if k.scopes else [],
                "expires_at": k.expires_at.isoformat() if k.expires_at else None,
                "last_used_at": k.last_used_at.isoformat() if k.last_used_at else None,
                "status": k.status,
                "created_at": k.created_at.isoformat() if k.created_at else None,
            }
            for k in keys
        ]
