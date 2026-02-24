"""Replication manager — snapshot scheduling and cross-region copies."""

import json
import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.replication_schedule import ReplicationSchedule
from app.models.resource import Resource
from app.models.snapshot import Snapshot
from app.providers.base import wait_for_status
from app.providers.factory import get_vpc_provider

logger = logging.getLogger(__name__)

_TIER_RPO: dict[str, float] = {
    "essential": 24.0,
    "business": 4.0,
    "critical": 1.0,
    "always_on": 0.25,
}


def _extract_provider_id(crn: str) -> str:
    """Extract the IBM Cloud resource ID from a CRN.

    CRN format: crn:v1:bluemix:public:is:{region}:a/{account}::{type}:{id}
    """
    if "::" in crn:
        parts = crn.split("::")
        if len(parts) >= 2:
            type_and_id = parts[-1]
            if ":" in type_and_id:
                return type_and_id.split(":", 1)[1]
            return type_and_id
    return crn


class ReplicationManager:
    """Orchestrates snapshot scheduling and cross-region copies."""

    async def create_schedule(self, app_id: UUID, db: AsyncSession) -> ReplicationSchedule:
        result = await db.execute(
            select(Application).where(Application.id == app_id)
        )
        app = result.scalar_one_or_none()
        if not app:
            raise ValueError(f"Application {app_id} not found")

        # Check existing
        existing = await db.execute(
            select(ReplicationSchedule).where(
                ReplicationSchedule.application_id == app_id
            )
        )
        schedule = existing.scalar_one_or_none()

        rpo = _TIER_RPO.get(app.tier, 24.0)
        now = datetime.now(UTC)

        if schedule:
            schedule.rpo_target_hours = rpo
            schedule.snapshot_interval_hours = rpo
            schedule.target_region = app.target_region
            schedule.status = "active"
            schedule.next_snapshot_at = now + timedelta(hours=rpo)
        else:
            schedule = ReplicationSchedule(
                application_id=app_id,
                status="active",
                rpo_target_hours=rpo,
                snapshot_interval_hours=rpo,
                target_region=app.target_region,
                next_snapshot_at=now + timedelta(hours=rpo),
            )
            db.add(schedule)

        await db.commit()
        await db.refresh(schedule)
        return schedule

    async def take_snapshot(self, app_id: UUID, db: AsyncSession) -> list[Snapshot]:
        result = await db.execute(
            select(Application).where(Application.id == app_id)
        )
        app = result.scalar_one_or_none()
        if not app:
            raise ValueError(f"Application {app_id} not found")

        # Get assigned volumes
        vol_result = await db.execute(
            select(Resource).where(
                Resource.application_id == app_id,
                Resource.resource_type == "volume",
            )
        )
        volumes = vol_result.scalars().all()

        provider = get_vpc_provider()
        now = datetime.now(UTC)
        snapshots = []

        for vol in volumes:
            # Extract IBM Cloud volume ID from raw_data, not DB UUID
            raw = json.loads(vol.raw_data) if vol.raw_data and vol.raw_data != "{}" else {}
            provider_volume_id = raw.get("id")
            if not provider_volume_id:
                # Fallback: extract from CRN
                provider_volume_id = _extract_provider_id(vol.crn)

            snap_data = await provider.create_snapshot(provider_volume_id)

            # Poll until snapshot is available
            provider_snapshot_id = snap_data.get("id", "")
            if snap_data.get("status") != "available" and provider_snapshot_id:
                try:
                    snap_data = await wait_for_status(
                        provider.get_snapshot, provider_snapshot_id,
                        target_status="available", timeout=300,
                    )
                except (TimeoutError, RuntimeError) as e:
                    logger.warning("Snapshot %s polling: %s", provider_snapshot_id, e)

            snapshot = Snapshot(
                resource_id=vol.id,
                snapshot_crn=snap_data.get("crn", f"crn:snapshot:{provider_snapshot_id}"),
                status=snap_data.get("status", "available"),
                region=app.source_region,
                size_gb=snap_data.get("size_gb", 0),
                captured_at=now,
            )
            db.add(snapshot)
            snapshots.append(snapshot)

        # Update schedule timestamps
        sched_result = await db.execute(
            select(ReplicationSchedule).where(
                ReplicationSchedule.application_id == app_id
            )
        )
        schedule = sched_result.scalar_one_or_none()
        if schedule:
            schedule.last_snapshot_at = now
            schedule.next_snapshot_at = now + timedelta(
                hours=schedule.snapshot_interval_hours
            )
            schedule.last_error = None

        await db.commit()
        for s in snapshots:
            await db.refresh(s)
        return snapshots

    async def copy_snapshots_cross_region(
        self, app_id: UUID, db: AsyncSession
    ) -> list[Snapshot]:
        result = await db.execute(
            select(Application).where(Application.id == app_id)
        )
        app = result.scalar_one_or_none()
        if not app:
            raise ValueError(f"Application {app_id} not found")

        # Find un-copied snapshots for this app's resources
        resource_ids_q = select(Resource.id).where(Resource.application_id == app_id)
        snap_result = await db.execute(
            select(Snapshot).where(
                Snapshot.resource_id.in_(resource_ids_q),
                Snapshot.copied_to_region.is_(None),
                Snapshot.status == "available",
            )
        )
        uncopied = snap_result.scalars().all()

        provider = get_vpc_provider()
        copies = []

        for snap in uncopied:
            # Extract IBM Cloud snapshot ID from CRN, not DB UUID
            provider_snapshot_id = _extract_provider_id(snap.snapshot_crn)

            copy_data = await provider.copy_snapshot_cross_region(
                provider_snapshot_id, app.target_region
            )
            copy_snapshot = Snapshot(
                resource_id=snap.resource_id,
                snapshot_crn=copy_data.get("crn", f"crn:snapshot:{copy_data.get('id', '')}"),
                status="available",
                region=app.target_region,
                size_gb=copy_data.get("size_gb", snap.size_gb),
                captured_at=snap.captured_at,
                copied_to_region=app.target_region,
            )
            db.add(copy_snapshot)
            snap.copied_to_region = app.target_region
            copies.append(copy_snapshot)

        await db.commit()
        for c in copies:
            await db.refresh(c)
        return copies

    async def get_replication_status(
        self, app_id: UUID, db: AsyncSession
    ) -> dict:
        result = await db.execute(
            select(Application).where(Application.id == app_id)
        )
        app = result.scalar_one_or_none()
        if not app:
            raise ValueError(f"Application {app_id} not found")

        sched_result = await db.execute(
            select(ReplicationSchedule).where(
                ReplicationSchedule.application_id == app_id
            )
        )
        schedule = sched_result.scalar_one_or_none()

        now = datetime.now(UTC)

        if not schedule:
            return {
                "application_id": str(app_id),
                "application_name": app.name,
                "status": "unprotected",
                "last_snapshot_at": None,
                "next_snapshot_at": None,
                "rpo_target_hours": _TIER_RPO.get(app.tier, 24.0),
                "rpo_actual_hours": None,
            }

        rpo_actual = None
        if schedule.last_snapshot_at:
            last = schedule.last_snapshot_at
            if last.tzinfo is None:
                last = last.replace(tzinfo=UTC)
            delta = now - last
            rpo_actual = round(delta.total_seconds() / 3600, 2)

        # Determine status
        if schedule.status == "error":
            status = "at_risk"
        elif rpo_actual is not None and rpo_actual > schedule.rpo_target_hours:
            status = "at_risk"
        elif schedule.last_snapshot_at is not None:
            status = "protected"
        else:
            status = "unprotected"

        return {
            "application_id": str(app_id),
            "application_name": app.name,
            "status": status,
            "last_snapshot_at": (
                schedule.last_snapshot_at.isoformat()
                if schedule.last_snapshot_at
                else None
            ),
            "next_snapshot_at": (
                schedule.next_snapshot_at.isoformat()
                if schedule.next_snapshot_at
                else None
            ),
            "rpo_target_hours": schedule.rpo_target_hours,
            "rpo_actual_hours": rpo_actual,
        }

    async def get_all_replication_status(self, db: AsyncSession) -> list[dict]:
        result = await db.execute(select(Application))
        apps = result.scalars().all()
        statuses = []
        for app in apps:
            status = await self.get_replication_status(app.id, db)
            statuses.append(status)
        return statuses
