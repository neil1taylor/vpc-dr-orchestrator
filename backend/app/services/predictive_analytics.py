"""Predictive analytics service — trend extrapolation for proactive DR management.

Uses simple linear regression on recent data points to predict upcoming:
- RPO breaches
- Storage capacity exhaustion
- Snapshot failures
- Replication lag spikes
"""

import json
import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.failure_prediction import FailurePrediction
from app.models.replication_schedule import ReplicationSchedule
from app.models.resource import Resource
from app.models.snapshot import Snapshot

logger = logging.getLogger(__name__)

# Look-back window for trend analysis
LOOKBACK_DAYS = 30


def _linear_regression(
    points: list[tuple[float, float]],
) -> tuple[float, float] | None:
    """Simple ordinary-least-squares linear regression.

    Args:
        points: List of (x, y) tuples.

    Returns:
        ``(slope, intercept)`` or ``None`` if insufficient data.
    """
    n = len(points)
    if n < 2:
        return None

    sum_x = sum(p[0] for p in points)
    sum_y = sum(p[1] for p in points)
    sum_xy = sum(p[0] * p[1] for p in points)
    sum_x2 = sum(p[0] ** 2 for p in points)

    denom = n * sum_x2 - sum_x**2
    if denom == 0:
        return None

    slope = (n * sum_xy - sum_x * sum_y) / denom
    intercept = (sum_y - slope * sum_x) / n
    return slope, intercept


class PredictiveAnalyticsService:
    """Generates and manages failure predictions using trend extrapolation."""

    # ---- Public API ----

    async def predict_rpo_breaches(self, db: AsyncSession) -> list[FailurePrediction]:
        """Extrapolate RPO trends and predict upcoming breaches.

        For each application with a replication schedule, check whether the
        trend in time-since-last-snapshot is heading toward an RPO violation.
        """
        predictions: list[FailurePrediction] = []

        schedules_result = await db.execute(select(ReplicationSchedule))
        schedules = list(schedules_result.scalars().all())

        now = datetime.now(UTC)
        cutoff = now - timedelta(days=LOOKBACK_DAYS)

        for schedule in schedules:
            if not schedule.application_id:
                continue

            # Gather snapshots for the application's resources
            resource_result = await db.execute(
                select(Resource.id).where(
                    Resource.application_id == schedule.application_id
                )
            )
            resource_ids = [r for (r,) in resource_result.all()]
            if not resource_ids:
                continue

            snap_result = await db.execute(
                select(Snapshot)
                .where(
                    Snapshot.resource_id.in_(resource_ids),
                    Snapshot.captured_at >= cutoff,
                )
                .order_by(Snapshot.captured_at.asc())
            )
            snapshots = list(snap_result.scalars().all())

            if len(snapshots) < 2:
                continue

            # Build time series of gap-hours between consecutive snapshots
            gaps: list[tuple[float, float]] = []
            for i in range(1, len(snapshots)):
                prev_at = snapshots[i - 1].captured_at
                curr_at = snapshots[i].captured_at
                if prev_at and curr_at:
                    if prev_at.tzinfo is None:
                        prev_at = prev_at.replace(tzinfo=UTC)
                    if curr_at.tzinfo is None:
                        curr_at = curr_at.replace(tzinfo=UTC)
                    x = (curr_at - cutoff).total_seconds() / 3600  # hours since cutoff
                    gap_hours = (curr_at - prev_at).total_seconds() / 3600
                    gaps.append((x, gap_hours))

            result = _linear_regression(gaps)
            if result is None:
                continue

            slope, intercept = result

            # If the gap trend is increasing, project when it exceeds RPO target
            if slope <= 0:
                continue  # Gaps are stable or shrinking

            target_hours = schedule.rpo_target_hours
            current_gap = gaps[-1][1]

            if current_gap >= target_hours:
                # Already breaching — predict immediate
                hours_until = 0.0
            else:
                # Hours until projected gap equals target
                hours_until = (target_hours - current_gap) / slope

            if hours_until > 720:  # Skip if > 30 days out
                continue

            predicted_time = now + timedelta(hours=hours_until)
            probability = min(1.0, max(0.1, 1.0 - (hours_until / 720)))
            confidence_val = min(1.0, len(gaps) / 20)

            factors = [
                f"Snapshot gap trend: +{slope:.2f}h per measurement",
                f"Current gap: {current_gap:.1f}h (target: {target_hours}h)",
                f"Based on {len(gaps)} data points over {LOOKBACK_DAYS} days",
            ]

            prediction = FailurePrediction(
                application_id=schedule.application_id,
                prediction_type="rpo_breach",
                probability=round(probability, 3),
                predicted_at=predicted_time,
                confidence=round(confidence_val, 3),
                factors=json.dumps(factors),
                recommendation=(
                    f"Consider increasing snapshot frequency. Current gap trend "
                    f"suggests RPO target of {target_hours}h may be breached "
                    f"within {hours_until:.0f} hours."
                ),
            )
            db.add(prediction)
            predictions.append(prediction)

        if predictions:
            await db.commit()
        return predictions

    async def predict_capacity_exhaustion(
        self, db: AsyncSession
    ) -> list[FailurePrediction]:
        """Project storage growth and predict when capacity limits are reached.

        Analyses snapshot size trends per application to forecast when total
        snapshot storage will exceed a practical threshold.
        """
        predictions: list[FailurePrediction] = []

        now = datetime.now(UTC)
        cutoff = now - timedelta(days=LOOKBACK_DAYS)

        apps_result = await db.execute(select(Application))
        apps = list(apps_result.scalars().all())

        for app in apps:
            resource_result = await db.execute(
                select(Resource.id).where(Resource.application_id == app.id)
            )
            resource_ids = [r for (r,) in resource_result.all()]
            if not resource_ids:
                continue

            # Aggregate daily snapshot storage
            snap_result = await db.execute(
                select(Snapshot)
                .where(
                    Snapshot.resource_id.in_(resource_ids),
                    Snapshot.captured_at >= cutoff,
                )
                .order_by(Snapshot.captured_at.asc())
            )
            snapshots = list(snap_result.scalars().all())

            if len(snapshots) < 3:
                continue

            # Build cumulative storage time series
            points: list[tuple[float, float]] = []
            cumulative_gb = 0.0
            for snap in snapshots:
                if snap.captured_at and snap.size_gb:
                    captured = snap.captured_at
                    if captured.tzinfo is None:
                        captured = captured.replace(tzinfo=UTC)
                    x = (captured - cutoff).total_seconds() / 86400  # days since cutoff
                    cumulative_gb += snap.size_gb
                    points.append((x, cumulative_gb))

            result = _linear_regression(points)
            if result is None:
                continue

            slope, intercept = result

            if slope <= 0:
                continue  # Storage not growing

            # Default capacity threshold: 10 TB (10240 GB)
            capacity_gb = 10240.0
            current_gb = points[-1][1]

            if current_gb >= capacity_gb:
                days_until = 0.0
            else:
                days_until = (capacity_gb - current_gb) / slope

            if days_until > 365:
                continue  # More than a year away

            predicted_time = now + timedelta(days=days_until)
            probability = min(1.0, max(0.1, 1.0 - (days_until / 365)))
            confidence_val = min(1.0, len(points) / 20)

            factors = [
                f"Storage growth rate: {slope:.2f} GB/day",
                f"Current total: {current_gb:.1f} GB",
                f"Projected capacity limit: {capacity_gb:.0f} GB",
                f"Based on {len(points)} snapshots over {LOOKBACK_DAYS} days",
            ]

            prediction = FailurePrediction(
                application_id=app.id,
                prediction_type="capacity_exhaustion",
                probability=round(probability, 3),
                predicted_at=predicted_time,
                confidence=round(confidence_val, 3),
                factors=json.dumps(factors),
                recommendation=(
                    f"Storage is growing at {slope:.1f} GB/day. "
                    f"Consider implementing snapshot retention policies or "
                    f"increasing storage capacity before {predicted_time.strftime('%Y-%m-%d')}."
                ),
            )
            db.add(prediction)
            predictions.append(prediction)

        if predictions:
            await db.commit()
        return predictions

    async def predict_snapshot_failures(
        self, db: AsyncSession
    ) -> list[FailurePrediction]:
        """Analyse snapshot failure patterns and predict upcoming failures.

        Looks at the ratio of failed snapshots over time; if the failure rate
        is trending upward, generates a prediction.
        """
        predictions: list[FailurePrediction] = []

        now = datetime.now(UTC)
        cutoff = now - timedelta(days=LOOKBACK_DAYS)

        apps_result = await db.execute(select(Application))
        apps = list(apps_result.scalars().all())

        for app in apps:
            resource_result = await db.execute(
                select(Resource.id).where(Resource.application_id == app.id)
            )
            resource_ids = [r for (r,) in resource_result.all()]
            if not resource_ids:
                continue

            snap_result = await db.execute(
                select(Snapshot)
                .where(
                    Snapshot.resource_id.in_(resource_ids),
                    Snapshot.captured_at >= cutoff,
                )
                .order_by(Snapshot.captured_at.asc())
            )
            snapshots = list(snap_result.scalars().all())

            if len(snapshots) < 5:
                continue

            # Compute rolling failure rate in windows of 5 snapshots
            window = 5
            rates: list[tuple[float, float]] = []
            for i in range(window, len(snapshots) + 1):
                batch = snapshots[i - window : i]
                failures = sum(1 for s in batch if s.status == "failed")
                rate = failures / window

                ref_snap = batch[-1]
                if ref_snap.captured_at:
                    captured = ref_snap.captured_at
                    if captured.tzinfo is None:
                        captured = captured.replace(tzinfo=UTC)
                    x = (captured - cutoff).total_seconds() / 86400
                    rates.append((x, rate))

            result = _linear_regression(rates)
            if result is None:
                continue

            slope, intercept = result

            if slope <= 0:
                continue  # Failure rate is stable or decreasing

            current_rate = rates[-1][1]
            if current_rate < 0.05:
                continue  # Very low failure rate

            # Project when failure rate would reach 50%
            if current_rate >= 0.5:
                days_until = 0.0
            else:
                days_until = (0.5 - current_rate) / slope

            if days_until > 90:
                continue

            predicted_time = now + timedelta(days=days_until)
            probability = min(1.0, max(0.2, current_rate + slope * 7))
            confidence_val = min(1.0, len(rates) / 15)

            factors = [
                f"Failure rate trend: +{slope:.4f}/day",
                f"Current failure rate: {current_rate:.1%}",
                f"Based on {len(snapshots)} snapshots over {LOOKBACK_DAYS} days",
            ]

            prediction = FailurePrediction(
                application_id=app.id,
                prediction_type="snapshot_failure",
                probability=round(probability, 3),
                predicted_at=predicted_time,
                confidence=round(confidence_val, 3),
                factors=json.dumps(factors),
                recommendation=(
                    f"Snapshot failure rate is increasing ({current_rate:.0%} currently). "
                    f"Investigate storage health, API rate limits, and volume status "
                    f"for {app.name}."
                ),
            )
            db.add(prediction)
            predictions.append(prediction)

        if predictions:
            await db.commit()
        return predictions

    async def get_predictions(
        self,
        application_id: UUID | None,
        db: AsyncSession,
    ) -> list[FailurePrediction]:
        """List active (non-resolved) predictions, optionally filtered by app."""
        stmt = select(FailurePrediction).where(
            FailurePrediction.resolved.is_(False)
        )
        if application_id:
            stmt = stmt.where(
                FailurePrediction.application_id == application_id
            )
        stmt = stmt.order_by(FailurePrediction.probability.desc())

        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def resolve_prediction(
        self,
        prediction_id: UUID,
        db: AsyncSession,
    ) -> FailurePrediction | None:
        """Mark a single prediction as resolved."""
        result = await db.execute(
            select(FailurePrediction).where(FailurePrediction.id == prediction_id)
        )
        prediction = result.scalar_one_or_none()
        if prediction:
            prediction.resolved = True
            await db.commit()
            await db.refresh(prediction)
        return prediction

    async def refresh_predictions(self, db: AsyncSession) -> list[FailurePrediction]:
        """Recalculate all predictions.

        Marks existing unresolved predictions as resolved and generates fresh ones.
        """
        # Resolve all current predictions
        existing_result = await db.execute(
            select(FailurePrediction).where(
                FailurePrediction.resolved.is_(False)
            )
        )
        for pred in existing_result.scalars().all():
            pred.resolved = True
        await db.commit()

        # Generate fresh predictions
        all_predictions: list[FailurePrediction] = []
        all_predictions.extend(await self.predict_rpo_breaches(db))
        all_predictions.extend(await self.predict_capacity_exhaustion(db))
        all_predictions.extend(await self.predict_snapshot_failures(db))
        return all_predictions


predictive_analytics_service = PredictiveAnalyticsService()
