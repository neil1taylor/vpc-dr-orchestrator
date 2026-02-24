"""Weighted confidence scoring service for DR readiness assessment.

Score components (total 100):
- Protection coverage:         25 pts (resources assigned + snapshots exist)
- RPO compliance:              25 pts (snapshots within RPO target)
- Test recency:                20 pts (DR test within 30 days)
- Replication health:          15 pts (active schedule, no errors)
- Configuration completeness:  15 pts (target region, tier, runbook)
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.replication_schedule import ReplicationSchedule
from app.models.resource import Resource
from app.models.runbook import Runbook
from app.models.snapshot import Snapshot

# Try to import DRTest for test recency scoring; it may not exist in all setups.
try:
    from app.models.dr_test import DRTest
except ImportError:
    DRTest = None  # type: ignore[assignment,misc]


class ConfidenceService:
    """Weighted confidence scoring with detailed breakdown."""

    async def calculate_readiness(
        self, application_id: UUID, db: AsyncSession
    ) -> int:
        """Calculate overall weighted readiness score (0-100)."""
        breakdown = await self.get_readiness_breakdown(application_id, db)
        return breakdown["total_score"]

    async def get_readiness_breakdown(
        self, application_id: UUID, db: AsyncSession
    ) -> dict:
        """Return detailed breakdown of readiness score per component."""
        result = await db.execute(
            select(Application).where(Application.id == application_id)
        )
        app = result.scalar_one_or_none()
        if not app:
            return {
                "total_score": 0,
                "components": {},
                "application_id": str(application_id),
            }

        components: dict[str, dict] = {}

        # --- 1. Protection coverage (25 pts) ---
        # Resources assigned: 15 pts; At least one snapshot exists: 10 pts
        assigned_result = await db.execute(
            select(func.count(Resource.id)).where(
                Resource.application_id == application_id
            )
        )
        assigned_count = assigned_result.scalar_one()

        resource_ids_q = select(Resource.id).where(
            Resource.application_id == application_id
        )
        snap_count_result = await db.execute(
            select(func.count(Snapshot.id)).where(
                Snapshot.resource_id.in_(resource_ids_q),
                Snapshot.status == "available",
            )
        )
        snapshot_count = snap_count_result.scalar_one()

        protection_score = 0
        if assigned_count > 0:
            protection_score += 15
        if snapshot_count > 0:
            protection_score += 10

        components["protection_coverage"] = {
            "label": "Protection Coverage",
            "score": protection_score,
            "max": 25,
            "details": f"{assigned_count} resources assigned, {snapshot_count} snapshots available",
        }

        # --- 2. RPO compliance (25 pts) ---
        sched_result = await db.execute(
            select(ReplicationSchedule).where(
                ReplicationSchedule.application_id == application_id
            )
        )
        schedule = sched_result.scalar_one_or_none()

        rpo_score = 0
        rpo_details = "No replication schedule"
        if schedule and schedule.last_snapshot_at:
            last_snap = schedule.last_snapshot_at
            if last_snap.tzinfo is None:
                last_snap = last_snap.replace(tzinfo=UTC)
            now = datetime.now(UTC)
            hours_since = (now - last_snap).total_seconds() / 3600
            if hours_since <= schedule.rpo_target_hours:
                rpo_score = 25
                rpo_details = (
                    f"Within RPO: {hours_since:.1f}h since last snapshot "
                    f"(target: {schedule.rpo_target_hours}h)"
                )
            elif hours_since <= schedule.rpo_target_hours * 1.5:
                rpo_score = 15
                rpo_details = (
                    f"Approaching RPO limit: {hours_since:.1f}h since last snapshot "
                    f"(target: {schedule.rpo_target_hours}h)"
                )
            else:
                rpo_score = 5
                rpo_details = (
                    f"RPO exceeded: {hours_since:.1f}h since last snapshot "
                    f"(target: {schedule.rpo_target_hours}h)"
                )
        elif schedule:
            rpo_score = 5
            rpo_details = "Schedule exists but no snapshots taken yet"

        components["rpo_compliance"] = {
            "label": "RPO Compliance",
            "score": rpo_score,
            "max": 25,
            "details": rpo_details,
        }

        # --- 3. Test recency (20 pts) ---
        test_score = 0
        test_details = "No DR tests recorded"

        if DRTest is not None:
            thirty_days_ago = datetime.now(UTC) - timedelta(days=30)
            test_result = await db.execute(
                select(func.count(DRTest.id)).where(
                    DRTest.application_id == application_id,
                    DRTest.created_at >= thirty_days_ago,
                )
            )
            recent_test_count = test_result.scalar_one()

            if recent_test_count > 0:
                test_score = 20
                test_details = f"{recent_test_count} DR test(s) in the last 30 days"
            else:
                # Check if any test ever ran
                any_test_result = await db.execute(
                    select(func.count(DRTest.id)).where(
                        DRTest.application_id == application_id
                    )
                )
                any_tests = any_test_result.scalar_one()
                if any_tests > 0:
                    test_score = 5
                    test_details = (
                        f"{any_tests} test(s) recorded but none in the last 30 days"
                    )

        components["test_recency"] = {
            "label": "Test Recency",
            "score": test_score,
            "max": 20,
            "details": test_details,
        }

        # --- 4. Replication health (15 pts) ---
        replication_score = 0
        replication_details = "No replication schedule"
        if schedule:
            if schedule.status == "active" and not schedule.last_error:
                replication_score = 15
                replication_details = "Active schedule, no errors"
            elif schedule.status == "active" and schedule.last_error:
                replication_score = 8
                replication_details = f"Active with errors: {schedule.last_error}"
            elif schedule.status == "paused":
                replication_score = 5
                replication_details = "Schedule is paused"
            else:
                replication_score = 2
                replication_details = f"Schedule status: {schedule.status}"

        components["replication_health"] = {
            "label": "Replication Health",
            "score": replication_score,
            "max": 15,
            "details": replication_details,
        }

        # --- 5. Configuration completeness (15 pts) ---
        config_score = 0
        config_items: list[str] = []

        # Target region configured (5 pts)
        if app.target_region:
            config_score += 5
            config_items.append("target region")

        # Tier set to non-default (5 pts — any tier is valid)
        if app.tier:
            config_score += 5
            config_items.append("DR tier")

        # Runbook exists (5 pts)
        runbook_result = await db.execute(
            select(func.count(Runbook.id)).where(
                Runbook.application_id == application_id
            )
        )
        runbook_count = runbook_result.scalar_one()
        if runbook_count > 0:
            config_score += 5
            config_items.append("runbook")

        configured = ", ".join(config_items) if config_items else "none"
        components["configuration_completeness"] = {
            "label": "Configuration Completeness",
            "score": config_score,
            "max": 15,
            "details": f"Configured: {configured}",
        }

        total_score = min(
            protection_score
            + rpo_score
            + test_score
            + replication_score
            + config_score,
            100,
        )

        return {
            "total_score": total_score,
            "components": components,
            "application_id": str(application_id),
            "application_name": app.name,
            "tier": app.tier,
        }


confidence_service = ConfidenceService()
