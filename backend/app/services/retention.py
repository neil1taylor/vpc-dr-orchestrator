"""Retention policy service — tier-based snapshot retention and cleanup."""

import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.resource import Resource
from app.models.snapshot import Snapshot
from app.providers.factory import get_vpc_provider

logger = logging.getLogger(__name__)

# Retention rules per tier:
# Each tier has a list of (interval_label, max_age_hours) tuples.
# Snapshots older than max_age for their interval are marked expired.
RETENTION_POLICIES: dict[str, list[tuple[str, int]]] = {
    "essential": [
        ("daily", 7 * 24),  # daily snapshots kept 7 days
    ],
    "business": [
        ("frequent", 48),  # 4-hour snapshots kept 48 hours
        ("daily", 30 * 24),  # daily snapshots kept 30 days
    ],
    "critical": [
        ("frequent", 72),  # frequent snapshots kept 72 hours
        ("daily", 90 * 24),  # daily snapshots kept 90 days
    ],
    "always_on": [
        ("continuous", 168),  # continuous snapshots kept 7 days
        ("daily", 365 * 24),  # daily snapshots kept 1 year
    ],
}


def _extract_provider_id(crn: str) -> str:
    """Extract the IBM Cloud resource ID from a CRN."""
    if "::" in crn:
        parts = crn.split("::")
        if len(parts) >= 2:
            type_and_id = parts[-1]
            if ":" in type_and_id:
                return type_and_id.split(":", 1)[1]
            return type_and_id
    return crn


class RetentionPolicyService:
    """Manages snapshot retention based on DR tier policies."""

    def get_policy(self, tier: str) -> list[tuple[str, int]]:
        return RETENTION_POLICIES.get(tier, RETENTION_POLICIES["essential"])

    def compute_expiry(self, tier: str, captured_at: datetime) -> datetime:
        """Compute expiry time for a snapshot based on its tier."""
        policy = self.get_policy(tier)
        # Use the longest retention window
        max_hours = max(hours for _, hours in policy)
        return captured_at + timedelta(hours=max_hours)

    async def apply_retention(
        self, application_id: UUID, db: AsyncSession
    ) -> dict[str, int]:
        """Mark expired snapshots for an application. Returns counts."""
        result = await db.execute(
            select(Application).where(Application.id == application_id)
        )
        app = result.scalar_one_or_none()
        if not app:
            return {"marked_expired": 0, "total_checked": 0}

        policy = self.get_policy(app.tier)
        max_age_hours = max(hours for _, hours in policy)
        cutoff = datetime.now(UTC) - timedelta(hours=max_age_hours)

        # Find snapshots for this app's resources
        resource_ids_q = select(Resource.id).where(Resource.application_id == application_id)
        snap_result = await db.execute(
            select(Snapshot).where(
                Snapshot.resource_id.in_(resource_ids_q),
                Snapshot.status == "available",
                Snapshot.captured_at.is_not(None),
            )
        )
        snapshots = snap_result.scalars().all()

        marked = 0
        for snap in snapshots:
            captured = snap.captured_at
            if captured and captured.tzinfo is None:
                captured = captured.replace(tzinfo=UTC)

            # Set retention tier if not set
            if not snap.retention_tier:
                snap.retention_tier = app.tier

            # Set expiry if not set
            if not snap.expires_at and captured:
                snap.expires_at = self.compute_expiry(app.tier, captured)

            # Mark expired
            if captured and captured < cutoff and snap.status != "expired":
                snap.status = "expired"
                marked += 1

        await db.commit()
        return {"marked_expired": marked, "total_checked": len(snapshots)}

    async def cleanup_expired(self, db: AsyncSession) -> int:
        """Delete expired snapshots from both provider and database."""
        now = datetime.now(UTC)
        result = await db.execute(
            select(Snapshot).where(
                Snapshot.expires_at.is_not(None),
                Snapshot.expires_at < now,
                Snapshot.status != "deleted",
            )
        )
        snapshots = result.scalars().all()

        provider = get_vpc_provider()
        deleted = 0

        for snap in snapshots:
            # Delete from provider if still marked as expired (not yet deleted)
            if snap.status == "expired":
                try:
                    provider_snapshot_id = _extract_provider_id(snap.snapshot_crn)
                    await provider.delete_snapshot(provider_snapshot_id)
                    logger.info("Deleted snapshot %s from provider", provider_snapshot_id)
                except Exception:
                    logger.warning(
                        "Failed to delete snapshot %s from provider (may already be deleted)",
                        snap.snapshot_crn,
                    )

            snap.status = "deleted"
            deleted += 1

        await db.commit()
        return deleted
