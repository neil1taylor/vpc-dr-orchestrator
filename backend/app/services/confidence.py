"""Confidence score calculator for DR applications.

Score components (total 100):
- Has resources assigned?       → 0 or 25 points
- Target region configured?     → 0 or 15 points
- Resource diversity (VSI+vol)  → 0 to 20 points
- Coverage ratio                → 0 to 20 points
- Replication health            → 0 to 20 points
"""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.replication_schedule import ReplicationSchedule
from app.models.resource import Resource


async def calculate_confidence(application_id: UUID, db: AsyncSession) -> int:
    # Load application
    result = await db.execute(select(Application).where(Application.id == application_id))
    app = result.scalar_one_or_none()
    if not app:
        return 0

    score = 0

    # Count assigned resources
    assigned_result = await db.execute(
        select(func.count(Resource.id)).where(Resource.application_id == application_id)
    )
    assigned_count = assigned_result.scalar_one()

    # 1. Has resources assigned? (25 points)
    if assigned_count > 0:
        score += 25

    # 2. Target region configured? (15 points)
    if app.target_region:
        score += 15

    # 3. Resource diversity — has both VSI and volume types (20 points)
    if assigned_count > 0:
        types_result = await db.execute(
            select(Resource.resource_type)
            .where(Resource.application_id == application_id)
            .distinct()
        )
        resource_types = {row[0] for row in types_result.all()}
        has_vsi = "vsi" in resource_types
        has_volume = "volume" in resource_types
        if has_vsi and has_volume:
            score += 20
        elif has_vsi or has_volume:
            score += 10

    # 4. Coverage ratio — assigned / total account resources (20 points)
    if assigned_count > 0:
        total_result = await db.execute(
            select(func.count(Resource.id)).where(Resource.account_id == app.account_id)
        )
        total_account_resources = total_result.scalar_one()
        if total_account_resources > 0:
            ratio = assigned_count / total_account_resources
            score += int(ratio * 20)

    # 5. Replication health (20 points)
    sched_result = await db.execute(
        select(ReplicationSchedule).where(
            ReplicationSchedule.application_id == application_id
        )
    )
    schedule = sched_result.scalar_one_or_none()
    if schedule:
        # Has schedule → 10 points
        score += 10
        # Last snapshot within RPO → 10 points
        if schedule.last_snapshot_at:
            last_snap = schedule.last_snapshot_at
            if last_snap.tzinfo is None:
                last_snap = last_snap.replace(tzinfo=UTC)
            now = datetime.now(UTC)
            hours_since = (now - last_snap).total_seconds() / 3600
            if hours_since <= schedule.rpo_target_hours:
                score += 10

    return min(score, 100)
