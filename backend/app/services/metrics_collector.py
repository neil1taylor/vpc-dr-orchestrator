"""Metrics collector — operational dashboard data for snapshots, storage, agents,
replication compliance, and events."""

import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import Date, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.alert import Alert
from app.models.application import Application
from app.models.dr_agent import DRAgent
from app.models.recovery import RecoveryEvent
from app.models.replication_schedule import ReplicationSchedule
from app.models.resource import Resource
from app.models.snapshot import Snapshot

logger = logging.getLogger(__name__)


class MetricsCollector:
    """Collects operational metrics for the dashboard."""

    async def get_snapshot_metrics(
        self, account_id: UUID, db: AsyncSession
    ) -> dict:
        """Snapshot rates (per hour/day), success/failure counts."""
        # Get resources belonging to this account's applications
        app_ids_q = select(Application.id).where(
            Application.account_id == account_id
        )
        resource_ids_q = select(Resource.id).where(
            Resource.application_id.in_(app_ids_q)
        )

        # Total snapshots
        total_result = await db.execute(
            select(func.count(Snapshot.id)).where(
                Snapshot.resource_id.in_(resource_ids_q)
            )
        )
        total_snapshots = total_result.scalar_one()

        # By status
        available_result = await db.execute(
            select(func.count(Snapshot.id)).where(
                Snapshot.resource_id.in_(resource_ids_q),
                Snapshot.status == "available",
            )
        )
        available_count = available_result.scalar_one()

        failed_result = await db.execute(
            select(func.count(Snapshot.id)).where(
                Snapshot.resource_id.in_(resource_ids_q),
                Snapshot.status == "failed",
            )
        )
        failed_count = failed_result.scalar_one()

        pending_result = await db.execute(
            select(func.count(Snapshot.id)).where(
                Snapshot.resource_id.in_(resource_ids_q),
                Snapshot.status == "pending",
            )
        )
        pending_count = pending_result.scalar_one()

        # Snapshots in last 24 hours
        twenty_four_hours_ago = datetime.now(UTC) - timedelta(hours=24)
        last_24h_result = await db.execute(
            select(func.count(Snapshot.id)).where(
                Snapshot.resource_id.in_(resource_ids_q),
                Snapshot.captured_at >= twenty_four_hours_ago,
            )
        )
        last_24h_count = last_24h_result.scalar_one()

        # Snapshots in last 1 hour
        one_hour_ago = datetime.now(UTC) - timedelta(hours=1)
        last_1h_result = await db.execute(
            select(func.count(Snapshot.id)).where(
                Snapshot.resource_id.in_(resource_ids_q),
                Snapshot.captured_at >= one_hour_ago,
            )
        )
        last_1h_count = last_1h_result.scalar_one()

        success_rate = (
            round((available_count / total_snapshots) * 100, 1)
            if total_snapshots > 0
            else 0.0
        )

        return {
            "total_snapshots": total_snapshots,
            "available": available_count,
            "failed": failed_count,
            "pending": pending_count,
            "last_24h": last_24h_count,
            "last_1h": last_1h_count,
            "success_rate": success_rate,
        }

    async def get_storage_metrics(
        self, account_id: UUID, db: AsyncSession
    ) -> dict:
        """Total snapshot storage, growth trend."""
        app_ids_q = select(Application.id).where(
            Application.account_id == account_id
        )
        resource_ids_q = select(Resource.id).where(
            Resource.application_id.in_(app_ids_q)
        )

        # Total storage
        total_result = await db.execute(
            select(func.coalesce(func.sum(Snapshot.size_gb), 0)).where(
                Snapshot.resource_id.in_(resource_ids_q),
                Snapshot.status == "available",
            )
        )
        total_gb = total_result.scalar_one()

        # Storage from snapshots taken in last 7 days (growth indicator)
        seven_days_ago = datetime.now(UTC) - timedelta(days=7)
        recent_result = await db.execute(
            select(func.coalesce(func.sum(Snapshot.size_gb), 0)).where(
                Snapshot.resource_id.in_(resource_ids_q),
                Snapshot.status == "available",
                Snapshot.captured_at >= seven_days_ago,
            )
        )
        recent_gb = recent_result.scalar_one()

        # Storage from snapshots taken in the 7 days before that
        fourteen_days_ago = datetime.now(UTC) - timedelta(days=14)
        prev_result = await db.execute(
            select(func.coalesce(func.sum(Snapshot.size_gb), 0)).where(
                Snapshot.resource_id.in_(resource_ids_q),
                Snapshot.status == "available",
                Snapshot.captured_at >= fourteen_days_ago,
                Snapshot.captured_at < seven_days_ago,
            )
        )
        prev_gb = prev_result.scalar_one()

        # Growth trend: positive means growing, negative means shrinking
        growth_gb = int(recent_gb) - int(prev_gb)

        return {
            "total_storage_gb": int(total_gb),
            "recent_7d_gb": int(recent_gb),
            "previous_7d_gb": int(prev_gb),
            "growth_gb": growth_gb,
            "growth_trend": (
                "growing" if growth_gb > 0 else "shrinking" if growth_gb < 0 else "stable"
            ),
        }

    async def get_agent_health(
        self, account_id: UUID, db: AsyncSession
    ) -> dict:
        """Agent count, online/offline, average heartbeat age."""
        agents_result = await db.execute(
            select(DRAgent).where(DRAgent.account_id == account_id)
        )
        agents = agents_result.scalars().all()

        now = datetime.now(UTC)
        online_count = 0
        offline_count = 0
        heartbeat_ages: list[float] = []

        for agent in agents:
            if agent.last_heartbeat:
                hb = agent.last_heartbeat
                if hb.tzinfo is None:
                    hb = hb.replace(tzinfo=UTC)
                age_seconds = (now - hb).total_seconds()
                heartbeat_ages.append(age_seconds)

                # Consider online if heartbeat within 5 minutes
                if age_seconds <= 300:
                    online_count += 1
                else:
                    offline_count += 1
            else:
                offline_count += 1

        avg_heartbeat_age = (
            round(sum(heartbeat_ages) / len(heartbeat_ages), 1)
            if heartbeat_ages
            else None
        )

        return {
            "total_agents": len(agents),
            "online": online_count,
            "offline": offline_count,
            "avg_heartbeat_age_seconds": avg_heartbeat_age,
            "agents": [
                {
                    "id": str(a.id),
                    "vsi_id": a.vsi_id,
                    "region": a.region,
                    "status": a.status,
                    "last_heartbeat": (
                        a.last_heartbeat.isoformat() if a.last_heartbeat else None
                    ),
                }
                for a in agents
            ],
        }

    # -- Account-agnostic aggregation methods (P2-G2) -------------------------

    async def collect_snapshot_metrics(self, db: AsyncSession) -> dict:
        """Count snapshots by status, calculate rates (snapshots/day) and
        success rates across all accounts."""
        total_result = await db.execute(select(func.count(Snapshot.id)))
        total = total_result.scalar_one()

        available_result = await db.execute(
            select(func.count(Snapshot.id)).where(Snapshot.status == "available")
        )
        available = available_result.scalar_one()

        failed_result = await db.execute(
            select(func.count(Snapshot.id)).where(Snapshot.status == "failed")
        )
        failed = failed_result.scalar_one()

        pending_result = await db.execute(
            select(func.count(Snapshot.id)).where(Snapshot.status == "pending")
        )
        pending = pending_result.scalar_one()

        expired_result = await db.execute(
            select(func.count(Snapshot.id)).where(Snapshot.status == "expired")
        )
        expired = expired_result.scalar_one()

        # Snapshots per day (last 7 days)
        seven_days_ago = datetime.now(UTC) - timedelta(days=7)
        recent_result = await db.execute(
            select(func.count(Snapshot.id)).where(
                Snapshot.captured_at >= seven_days_ago,
            )
        )
        recent_count = recent_result.scalar_one()
        snapshots_per_day = round(recent_count / 7, 1) if recent_count else 0.0

        # Snapshots in last 24 hours
        twenty_four_hours_ago = datetime.now(UTC) - timedelta(hours=24)
        last_24h_result = await db.execute(
            select(func.count(Snapshot.id)).where(
                Snapshot.captured_at >= twenty_four_hours_ago,
            )
        )
        last_24h = last_24h_result.scalar_one()

        success_rate = (
            round((available / total) * 100, 1) if total > 0 else 0.0
        )

        return {
            "total": total,
            "available": available,
            "failed": failed,
            "pending": pending,
            "expired": expired,
            "last_24h": last_24h,
            "snapshots_per_day": snapshots_per_day,
            "success_rate": success_rate,
        }

    async def collect_storage_metrics(self, db: AsyncSession) -> dict:
        """Estimate storage consumption from snapshots (count * avg size)."""
        total_result = await db.execute(
            select(func.coalesce(func.sum(Snapshot.size_gb), 0)).where(
                Snapshot.status == "available"
            )
        )
        total_gb = int(total_result.scalar_one())

        count_result = await db.execute(
            select(func.count(Snapshot.id)).where(
                Snapshot.status == "available"
            )
        )
        count = count_result.scalar_one()

        avg_size_gb = round(total_gb / count, 2) if count > 0 else 0.0

        # Cross-region storage (snapshots that have been copied)
        copied_result = await db.execute(
            select(func.coalesce(func.sum(Snapshot.size_gb), 0)).where(
                Snapshot.status == "available",
                Snapshot.copied_to_region.isnot(None),
            )
        )
        copied_gb = int(copied_result.scalar_one())

        return {
            "total_storage_gb": total_gb,
            "snapshot_count": count,
            "avg_snapshot_size_gb": avg_size_gb,
            "cross_region_storage_gb": copied_gb,
            "estimated_monthly_cost_usd": round(total_gb * 0.10, 2),  # ~$0.10/GB/mo estimate
        }

    async def collect_agent_metrics(self, db: AsyncSession) -> dict:
        """Count agents by status (online/offline/degraded)."""
        agents_result = await db.execute(select(DRAgent))
        agents = list(agents_result.scalars().all())

        now = datetime.now(UTC)
        online = 0
        offline = 0
        degraded = 0

        for agent in agents:
            if agent.status == "decommissioned":
                continue
            if agent.last_heartbeat:
                hb = agent.last_heartbeat
                if hb.tzinfo is None:
                    hb = hb.replace(tzinfo=UTC)
                age_seconds = (now - hb).total_seconds()
                if age_seconds <= 60:
                    online += 1
                elif age_seconds <= 300:
                    degraded += 1
                else:
                    offline += 1
            else:
                offline += 1

        return {
            "total": len(agents),
            "online": online,
            "offline": offline,
            "degraded": degraded,
            "decommissioned": sum(
                1 for a in agents if a.status == "decommissioned"
            ),
        }

    async def collect_replication_metrics(self, db: AsyncSession) -> dict:
        """RPO compliance percentages and at-risk counts."""
        sched_result = await db.execute(select(ReplicationSchedule))
        schedules = list(sched_result.scalars().all())

        now = datetime.now(UTC)
        total = len(schedules)
        compliant = 0
        at_risk = 0
        violated = 0
        no_data = 0

        for sched in schedules:
            if not sched.last_snapshot_at:
                no_data += 1
                continue

            last_snap = sched.last_snapshot_at
            if last_snap.tzinfo is None:
                last_snap = last_snap.replace(tzinfo=UTC)

            hours_since = (now - last_snap).total_seconds() / 3600

            if hours_since > sched.rpo_target_hours:
                violated += 1
            elif hours_since > sched.rpo_target_hours * 0.8:
                at_risk += 1
            else:
                compliant += 1

        compliance_pct = (
            round((compliant / total) * 100, 1) if total > 0 else 0.0
        )

        return {
            "total_schedules": total,
            "compliant": compliant,
            "at_risk": at_risk,
            "violated": violated,
            "no_data": no_data,
            "compliance_percentage": compliance_pct,
        }

    async def get_operational_dashboard(self, db: AsyncSession) -> dict:
        """Aggregate all metrics into a single response dict for the
        operational dashboard."""
        snapshot_metrics = await self.collect_snapshot_metrics(db)
        storage_metrics = await self.collect_storage_metrics(db)
        agent_metrics = await self.collect_agent_metrics(db)
        replication_metrics = await self.collect_replication_metrics(db)

        # Count active applications and alerts
        app_count_result = await db.execute(
            select(func.count(Application.id)).where(
                Application.status == "active"
            )
        )
        active_apps = app_count_result.scalar_one()

        active_alerts_result = await db.execute(
            select(func.count(Alert.id)).where(Alert.status == "active")
        )
        active_alerts = active_alerts_result.scalar_one()

        critical_alerts_result = await db.execute(
            select(func.count(Alert.id)).where(
                Alert.status == "active",
                Alert.severity == "critical",
            )
        )
        critical_alerts = critical_alerts_result.scalar_one()

        return {
            "snapshots": snapshot_metrics,
            "storage": storage_metrics,
            "agents": agent_metrics,
            "replication": replication_metrics,
            "applications": {
                "active": active_apps,
            },
            "alerts": {
                "active": active_alerts,
                "critical": critical_alerts,
            },
            "generated_at": datetime.now(UTC).isoformat(),
        }

    async def get_storage_trends(
        self, db: AsyncSession, days: int = 30
    ) -> list[dict]:
        """Return daily storage consumption trend data for the given period.

        Each entry contains the date and the cumulative storage (GB) of
        available snapshots captured on or before that date.
        """
        now = datetime.now(UTC)
        start_date = now - timedelta(days=days)

        # Get daily snapshot storage grouped by date
        result = await db.execute(
            select(
                cast(Snapshot.captured_at, Date).label("date"),
                func.coalesce(func.sum(Snapshot.size_gb), 0).label("daily_gb"),
                func.count(Snapshot.id).label("daily_count"),
            )
            .where(
                Snapshot.status == "available",
                Snapshot.captured_at >= start_date,
            )
            .group_by(cast(Snapshot.captured_at, Date))
            .order_by(cast(Snapshot.captured_at, Date))
        )
        rows = result.all()

        trends: list[dict] = []
        cumulative_gb = 0

        for row in rows:
            cumulative_gb += int(row.daily_gb)
            trends.append({
                "date": row.date.isoformat() if row.date else None,
                "daily_storage_gb": int(row.daily_gb),
                "daily_snapshot_count": int(row.daily_count),
                "cumulative_storage_gb": cumulative_gb,
            })

        return trends

    async def get_event_timeline(
        self, account_id: UUID, db: AsyncSession
    ) -> list[dict]:
        """Recent events (alerts, recoveries, tests) in chronological order."""
        # Get applications for this account
        apps_result = await db.execute(
            select(Application).where(Application.account_id == account_id)
        )
        apps = apps_result.scalars().all()
        app_ids = [app.id for app in apps]
        app_map = {app.id: app.name for app in apps}

        events: list[dict] = []

        if app_ids:
            # Recovery events
            recovery_result = await db.execute(
                select(RecoveryEvent)
                .where(RecoveryEvent.application_id.in_(app_ids))
                .order_by(RecoveryEvent.created_at.desc())
                .limit(20)
            )
            for ev in recovery_result.scalars().all():
                events.append({
                    "timestamp": (
                        ev.created_at.isoformat() if ev.created_at else None
                    ),
                    "event_type": "recovery",
                    "subtype": ev.event_type,
                    "title": f"{ev.event_type.capitalize()} — {ev.status}",
                    "application_name": app_map.get(ev.application_id, "Unknown"),
                    "status": ev.status,
                    "severity": (
                        "critical" if ev.status == "failed" else "info"
                    ),
                })

            # Alerts
            alert_result = await db.execute(
                select(Alert)
                .where(Alert.application_id.in_(app_ids))
                .order_by(Alert.created_at.desc())
                .limit(20)
            )
            for alert in alert_result.scalars().all():
                events.append({
                    "timestamp": (
                        alert.created_at.isoformat() if alert.created_at else None
                    ),
                    "event_type": "alert",
                    "subtype": alert.severity,
                    "title": alert.title,
                    "application_name": app_map.get(alert.application_id, "System")
                    if alert.application_id
                    else "System",
                    "status": alert.status,
                    "severity": alert.severity,
                })

            # DR Tests (if model exists)
            try:
                from app.models.dr_test import DRTest

                test_result = await db.execute(
                    select(DRTest)
                    .where(DRTest.application_id.in_(app_ids))
                    .order_by(DRTest.created_at.desc())
                    .limit(20)
                )
                for test in test_result.scalars().all():
                    events.append({
                        "timestamp": (
                            test.created_at.isoformat()
                            if test.created_at
                            else None
                        ),
                        "event_type": "test",
                        "subtype": "dr_test",
                        "title": f"DR Test — {test.status}",
                        "application_name": app_map.get(
                            test.application_id, "Unknown"
                        ),
                        "status": test.status,
                        "severity": (
                            "warning" if test.status == "failed" else "info"
                        ),
                    })
            except (ImportError, Exception):
                pass

        # Sort all events chronologically (most recent first)
        events.sort(key=lambda e: e["timestamp"] or "", reverse=True)

        # Limit to most recent 50
        return events[:50]


metrics_collector = MetricsCollector()
