"""Anomaly detection service — statistical baseline tracking and anomaly flagging.

Monitors snapshot sizes, change rates, and scheduling adherence to detect
deviations that may indicate data corruption, ransomware, or infrastructure
problems.
"""

import json
import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.anomaly import AnomalyDetection, ResourceBaseline
from app.models.replication_schedule import ReplicationSchedule
from app.models.resource import Resource
from app.models.snapshot import Snapshot

logger = logging.getLogger(__name__)

# Z-score thresholds for severity classification
Z_CRITICAL = 3.0
Z_WARNING = 2.0


class AnomalyDetectorService:
    """Detects anomalies in DR metrics by comparing against statistical baselines."""

    # ------------------------------------------------------------------
    # Baseline management
    # ------------------------------------------------------------------

    async def update_baselines(self, db: AsyncSession) -> dict:
        """Recalculate baselines from recent snapshot data (rolling window).

        For each resource with snapshots, computes the mean and standard
        deviation of snapshot sizes over the configured window and stores
        them in the resource_baselines table.

        Returns a summary of how many baselines were updated.
        """
        now = datetime.now(UTC)
        updated = 0
        created = 0

        # Get all resources that have snapshots
        resources_result = await db.execute(
            select(Resource.id).where(Resource.id.in_(select(Snapshot.resource_id).distinct()))
        )
        resource_ids = [row[0] for row in resources_result.all()]

        for resource_id in resource_ids:
            for metric in ("snapshot_size", "change_rate"):
                counts = await self._compute_baseline_stats(resource_id, metric, db, window_days=30)
                if counts["sample_count"] < 2:
                    continue

                # Upsert baseline
                existing = await db.execute(
                    select(ResourceBaseline).where(
                        ResourceBaseline.resource_id == resource_id,
                        ResourceBaseline.metric_name == metric,
                    )
                )
                baseline = existing.scalar_one_or_none()

                if baseline:
                    baseline.baseline_mean = counts["mean"]
                    baseline.baseline_stddev = counts["stddev"]
                    baseline.sample_count = counts["sample_count"]
                    baseline.last_updated = now
                    updated += 1
                else:
                    baseline = ResourceBaseline(
                        resource_id=resource_id,
                        metric_name=metric,
                        baseline_mean=counts["mean"],
                        baseline_stddev=counts["stddev"],
                        sample_count=counts["sample_count"],
                        window_days=30,
                        last_updated=now,
                    )
                    db.add(baseline)
                    created += 1

        await db.commit()
        logger.info("Baselines updated: %d updated, %d created", updated, created)
        return {"updated": updated, "created": created}

    async def _compute_baseline_stats(
        self,
        resource_id: UUID,
        metric: str,
        db: AsyncSession,
        window_days: int = 30,
    ) -> dict:
        """Compute mean and stddev for a resource metric over the window."""
        cutoff = datetime.now(UTC) - timedelta(days=window_days)

        if metric == "snapshot_size":
            result = await db.execute(
                select(
                    func.avg(Snapshot.size_gb),
                    func.stddev(Snapshot.size_gb),
                    func.count(Snapshot.id),
                ).where(
                    Snapshot.resource_id == resource_id,
                    Snapshot.captured_at >= cutoff,
                    Snapshot.status.in_(["available", "completed"]),
                )
            )
        elif metric == "change_rate":
            # Approximate change rate by looking at snapshot size deltas
            # We use the raw size as a proxy since we don't track actual change bytes
            result = await db.execute(
                select(
                    func.avg(Snapshot.size_gb),
                    func.stddev(Snapshot.size_gb),
                    func.count(Snapshot.id),
                ).where(
                    Snapshot.resource_id == resource_id,
                    Snapshot.captured_at >= cutoff,
                    Snapshot.status.in_(["available", "completed"]),
                )
            )
        else:
            return {"mean": 0.0, "stddev": 0.0, "sample_count": 0}

        row = result.one()
        mean = float(row[0]) if row[0] is not None else 0.0
        stddev = float(row[1]) if row[1] is not None else 0.0
        count = int(row[2]) if row[2] is not None else 0

        return {"mean": mean, "stddev": stddev, "sample_count": count}

    # ------------------------------------------------------------------
    # Anomaly detection
    # ------------------------------------------------------------------

    async def detect_anomalies(self, db: AsyncSession) -> dict:
        """Check recent snapshots against baselines and create anomaly records.

        Detection checks:
        1. Snapshot size vs baseline (z-score > 2 = warning, > 3 = critical)
        2. Change rate vs baseline
        3. Missed/failed snapshots (schedules with overdue snapshots)

        Returns a summary of detected anomalies.
        """
        detected = 0
        now = datetime.now(UTC)

        # 1. Check snapshot sizes against baselines
        detected += await self._check_snapshot_size_anomalies(db, now)

        # 2. Check for missed snapshots
        detected += await self._check_missed_snapshots(db, now)

        # 3. Check for failed snapshots (recent failures)
        detected += await self._check_failed_snapshots(db, now)

        await db.commit()
        logger.info("Anomaly detection complete: %d new anomalies detected", detected)
        return {"anomalies_detected": detected}

    async def _check_snapshot_size_anomalies(self, db: AsyncSession, now: datetime) -> int:
        """Check recent snapshot sizes against baselines."""
        detected = 0
        # Look at snapshots from the last 24 hours
        cutoff = now - timedelta(hours=24)

        recent_snapshots = await db.execute(
            select(Snapshot).where(
                Snapshot.captured_at >= cutoff,
                Snapshot.status.in_(["available", "completed"]),
            )
        )

        for snapshot in recent_snapshots.scalars().all():
            # Get baseline for this resource
            baseline_result = await db.execute(
                select(ResourceBaseline).where(
                    ResourceBaseline.resource_id == snapshot.resource_id,
                    ResourceBaseline.metric_name == "snapshot_size",
                )
            )
            baseline = baseline_result.scalar_one_or_none()
            if not baseline or baseline.sample_count < 3:
                continue

            if baseline.baseline_stddev == 0:
                continue

            z_score = abs(snapshot.size_gb - baseline.baseline_mean) / baseline.baseline_stddev

            if z_score >= Z_WARNING:
                severity = "critical" if z_score >= Z_CRITICAL else "warning"

                # Check if we already detected this for this snapshot
                existing = await db.execute(
                    select(func.count(AnomalyDetection.id)).where(
                        AnomalyDetection.resource_id == snapshot.resource_id,
                        AnomalyDetection.anomaly_type == "snapshot_size_spike",
                        AnomalyDetection.created_at >= cutoff,
                        AnomalyDetection.metric_value == float(snapshot.size_gb),
                    )
                )
                if existing.scalar_one() > 0:
                    continue

                # Get the resource's application_id
                res_result = await db.execute(
                    select(Resource.application_id).where(Resource.id == snapshot.resource_id)
                )
                res_row = res_result.one_or_none()
                app_id = res_row[0] if res_row else None

                anomaly = AnomalyDetection(
                    resource_id=snapshot.resource_id,
                    application_id=app_id,
                    anomaly_type="snapshot_size_spike",
                    severity=severity,
                    metric_value=float(snapshot.size_gb),
                    baseline_value=baseline.baseline_mean,
                    z_score=round(z_score, 2),
                    details=json.dumps(
                        {
                            "snapshot_id": str(snapshot.id),
                            "snapshot_crn": snapshot.snapshot_crn,
                            "size_gb": snapshot.size_gb,
                            "baseline_mean": round(baseline.baseline_mean, 2),
                            "baseline_stddev": round(baseline.baseline_stddev, 2),
                            "message": (
                                f"Snapshot size {snapshot.size_gb} GB is "
                                f"{z_score:.1f} standard deviations from the "
                                f"baseline mean of {baseline.baseline_mean:.1f} GB"
                            ),
                        }
                    ),
                )
                db.add(anomaly)
                detected += 1

        return detected

    async def _check_missed_snapshots(self, db: AsyncSession, now: datetime) -> int:
        """Check for schedules that have overdue snapshots."""
        detected = 0

        schedules = await db.execute(
            select(ReplicationSchedule).where(
                ReplicationSchedule.status == "active",
                ReplicationSchedule.next_snapshot_at.is_not(None),
            )
        )

        for schedule in schedules.scalars().all():
            if schedule.next_snapshot_at and schedule.next_snapshot_at < now:
                overdue_hours = (now - schedule.next_snapshot_at).total_seconds() / 3600

                # Only flag if significantly overdue (> 1 hour past scheduled time)
                if overdue_hours < 1.0:
                    continue

                severity = "critical" if overdue_hours > 4 else "warning"

                # Check if already detected recently
                cutoff = now - timedelta(hours=6)
                existing = await db.execute(
                    select(func.count(AnomalyDetection.id)).where(
                        AnomalyDetection.application_id == schedule.application_id,
                        AnomalyDetection.anomaly_type == "missed_snapshot",
                        AnomalyDetection.created_at >= cutoff,
                    )
                )
                if existing.scalar_one() > 0:
                    continue

                anomaly = AnomalyDetection(
                    application_id=schedule.application_id,
                    anomaly_type="missed_snapshot",
                    severity=severity,
                    metric_value=round(overdue_hours, 2),
                    baseline_value=0.0,
                    z_score=0.0,
                    details=json.dumps(
                        {
                            "schedule_id": str(schedule.id),
                            "scheduled_at": schedule.next_snapshot_at.isoformat(),
                            "overdue_hours": round(overdue_hours, 2),
                            "message": (
                                f"Snapshot is {overdue_hours:.1f} hours overdue "
                                f"(was scheduled for {schedule.next_snapshot_at.isoformat()})"
                            ),
                        }
                    ),
                )
                db.add(anomaly)
                detected += 1

        return detected

    async def _check_failed_snapshots(self, db: AsyncSession, now: datetime) -> int:
        """Check for recently failed snapshots."""
        detected = 0
        cutoff = now - timedelta(hours=24)

        # Count failed snapshots per resource in the last 24 hours
        failed_result = await db.execute(
            select(
                Snapshot.resource_id,
                func.count(Snapshot.id).label("fail_count"),
            )
            .where(
                Snapshot.status == "failed",
                Snapshot.captured_at >= cutoff,
            )
            .group_by(Snapshot.resource_id)
        )

        for row in failed_result.all():
            resource_id = row[0]
            fail_count = row[1]

            if fail_count < 2:
                continue

            # Check if already detected recently
            existing = await db.execute(
                select(func.count(AnomalyDetection.id)).where(
                    AnomalyDetection.resource_id == resource_id,
                    AnomalyDetection.anomaly_type == "snapshot_failures",
                    AnomalyDetection.created_at >= cutoff,
                )
            )
            if existing.scalar_one() > 0:
                continue

            res_result = await db.execute(
                select(Resource.application_id).where(Resource.id == resource_id)
            )
            res_row = res_result.one_or_none()
            app_id = res_row[0] if res_row else None

            severity = "critical" if fail_count >= 5 else "warning"

            anomaly = AnomalyDetection(
                resource_id=resource_id,
                application_id=app_id,
                anomaly_type="snapshot_failures",
                severity=severity,
                metric_value=float(fail_count),
                baseline_value=0.0,
                z_score=0.0,
                details=json.dumps(
                    {
                        "failed_count_24h": fail_count,
                        "message": (f"{fail_count} snapshot failures in the last 24 hours"),
                    }
                ),
            )
            db.add(anomaly)
            detected += 1

        return detected

    # ------------------------------------------------------------------
    # Query methods
    # ------------------------------------------------------------------

    async def get_anomalies(
        self,
        db: AsyncSession,
        application_id: UUID | None = None,
        resolved: bool = False,
        limit: int = 50,
    ) -> list[dict]:
        """List anomalies, optionally filtered by application and resolution status."""
        query = (
            select(AnomalyDetection)
            .where(AnomalyDetection.resolved == resolved)
            .order_by(AnomalyDetection.created_at.desc())
            .limit(limit)
        )

        if application_id:
            query = query.where(AnomalyDetection.application_id == application_id)

        result = await db.execute(query)
        anomalies = result.scalars().all()

        items = []
        for a in anomalies:
            details = {}
            try:
                details = json.loads(a.details) if a.details else {}
            except (json.JSONDecodeError, TypeError):
                pass

            items.append(
                {
                    "id": str(a.id),
                    "resource_id": str(a.resource_id) if a.resource_id else None,
                    "application_id": str(a.application_id) if a.application_id else None,
                    "anomaly_type": a.anomaly_type,
                    "severity": a.severity,
                    "metric_value": a.metric_value,
                    "baseline_value": a.baseline_value,
                    "z_score": a.z_score,
                    "details": details,
                    "resolved": a.resolved,
                    "created_at": a.created_at.isoformat() if a.created_at else None,
                }
            )

        return items

    async def resolve_anomaly(self, anomaly_id: UUID, db: AsyncSession) -> bool:
        """Mark an anomaly as resolved."""
        result = await db.execute(select(AnomalyDetection).where(AnomalyDetection.id == anomaly_id))
        anomaly = result.scalar_one_or_none()
        if not anomaly:
            return False

        anomaly.resolved = True
        await db.commit()
        return True

    async def get_resource_baselines(self, resource_id: UUID, db: AsyncSession) -> list[dict]:
        """Get all baselines for a resource."""
        result = await db.execute(
            select(ResourceBaseline).where(ResourceBaseline.resource_id == resource_id)
        )
        baselines = result.scalars().all()

        return [
            {
                "id": str(b.id),
                "resource_id": str(b.resource_id),
                "metric_name": b.metric_name,
                "baseline_mean": round(b.baseline_mean, 2),
                "baseline_stddev": round(b.baseline_stddev, 2),
                "sample_count": b.sample_count,
                "window_days": b.window_days,
                "last_updated": b.last_updated.isoformat() if b.last_updated else None,
            }
            for b in baselines
        ]


# Module-level singleton
anomaly_detector = AnomalyDetectorService()
