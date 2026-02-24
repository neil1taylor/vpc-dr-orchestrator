"""Timeline service — aggregates snapshots into a timeline for point-in-time recovery."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.recovery import RecoveryEvent
from app.models.replication_schedule import ReplicationSchedule
from app.models.resource import Resource
from app.models.snapshot import Snapshot


class TimelineService:
    """Aggregates snapshots, copies, and recovery events into a timeline."""

    async def get_timeline(
        self, application_id: UUID, db: AsyncSession
    ) -> list[dict]:
        """Aggregate snapshots into a timeline for an application."""
        result = await db.execute(
            select(Application).where(Application.id == application_id)
        )
        app = result.scalar_one_or_none()
        if not app:
            return []

        # Get RPO target from replication schedule
        sched_result = await db.execute(
            select(ReplicationSchedule).where(
                ReplicationSchedule.application_id == application_id
            )
        )
        schedule = sched_result.scalar_one_or_none()
        rpo_target_hours = schedule.rpo_target_hours if schedule else 24.0

        # Get resources for this application
        res_result = await db.execute(
            select(Resource).where(Resource.application_id == application_id)
        )
        resources = res_result.scalars().all()
        resource_map = {r.id: r.name for r in resources}
        resource_ids = list(resource_map.keys())

        if not resource_ids:
            return []

        # Get all snapshots for these resources
        snap_result = await db.execute(
            select(Snapshot)
            .where(Snapshot.resource_id.in_(resource_ids))
            .order_by(Snapshot.captured_at.asc())
        )
        snapshots = snap_result.scalars().all()

        # Get recovery events for this application
        rec_result = await db.execute(
            select(RecoveryEvent)
            .where(RecoveryEvent.application_id == application_id)
            .order_by(RecoveryEvent.created_at.asc())
        )
        recovery_events = rec_result.scalars().all()

        entries: list[dict] = []

        # Build snapshot entries and detect RPO violations
        prev_captured_at: datetime | None = None
        for snap in snapshots:
            timestamp = snap.captured_at or snap.created_at
            resource_name = resource_map.get(snap.resource_id, "Unknown")

            # Determine event type
            if snap.copied_to_region:
                event_type = "copy"
                label = f"Cross-region copy to {snap.copied_to_region}"
            else:
                event_type = "snapshot"
                label = f"Snapshot ({snap.size_gb} GB)"

            # Check for RPO violation
            annotation = None
            if prev_captured_at and snap.captured_at:
                gap_hours = (
                    snap.captured_at - prev_captured_at
                ).total_seconds() / 3600
                if gap_hours > rpo_target_hours:
                    annotation = (
                        f"RPO violation: {gap_hours:.1f}h gap "
                        f"exceeds {rpo_target_hours}h target"
                    )

            entries.append({
                "timestamp": timestamp.isoformat() if timestamp else None,
                "event_type": event_type,
                "label": label,
                "resource_name": resource_name,
                "snapshot_id": str(snap.id),
                "annotation": annotation,
            })

            if snap.captured_at and not snap.copied_to_region:
                prev_captured_at = snap.captured_at

        # Add recovery events
        for rec in recovery_events:
            timestamp = rec.created_at
            entries.append({
                "timestamp": timestamp.isoformat() if timestamp else None,
                "event_type": "recovery",
                "label": f"{rec.event_type.capitalize()} — {rec.status}",
                "resource_name": app.name,
                "snapshot_id": None,
                "annotation": rec.error_message if rec.status == "failed" else None,
            })

        # Sort all entries by timestamp
        entries.sort(key=lambda e: e["timestamp"] or "")

        return entries


timeline_service = TimelineService()
