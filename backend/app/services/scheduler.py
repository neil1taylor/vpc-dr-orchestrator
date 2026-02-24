"""Background snapshot scheduler.

Periodic snapshot creation, RPO compliance checking, and DR test scheduling.
"""

import asyncio
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.db.session import async_session_factory
from app.models.dr_test import TestSchedule
from app.models.replication_schedule import ReplicationSchedule
from app.services.alerting import AlertingService
from app.services.notification import NotificationDispatcher
from app.services.replication import ReplicationManager
from app.services.retention import RetentionPolicyService
from app.services.test_manager import test_manager

logger = logging.getLogger(__name__)

SCHEDULER_INTERVAL_SECONDS = 60
RPO_CHECK_INTERVAL_SECONDS = 900  # 15 minutes
DRIFT_CHECK_INTERVAL_SECONDS = 1800  # 30 minutes


class SnapshotScheduler:
    """Async background scheduler for snapshot creation and RPO compliance."""

    def __init__(self) -> None:
        self._running = False
        self._task: asyncio.Task | None = None  # type: ignore[type-arg]
        self._replication = ReplicationManager()
        self._retention = RetentionPolicyService()
        self._alerting = AlertingService()
        self._dispatcher = NotificationDispatcher()
        self._last_rpo_check: datetime | None = None
        self._last_drift_check_at: datetime | None = None
        self._last_monthly_report_month: int | None = None

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._run())
        logger.info("Snapshot scheduler started")

    async def stop(self) -> None:
        self._running = False
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Snapshot scheduler stopped")

    async def _run(self) -> None:
        """Main scheduler loop — checks for due schedules every 60 seconds."""
        while self._running:
            try:
                await self._tick()
            except Exception:
                logger.exception("Scheduler tick failed")

            try:
                await asyncio.sleep(SCHEDULER_INTERVAL_SECONDS)
            except asyncio.CancelledError:
                break

    async def _tick(self) -> None:
        """Single scheduler tick: process due snapshots and periodic RPO checks."""
        now = datetime.now(UTC)

        async with async_session_factory() as db:
            # Find schedules that are due
            result = await db.execute(
                select(ReplicationSchedule).where(
                    ReplicationSchedule.status == "active",
                    ReplicationSchedule.next_snapshot_at <= now,
                )
            )
            due_schedules = result.scalars().all()

            for schedule in due_schedules:
                await self._process_schedule(schedule, db)

            # Periodic RPO compliance check
            if (
                self._last_rpo_check is None
                or (now - self._last_rpo_check).total_seconds() >= RPO_CHECK_INTERVAL_SECONDS
            ):
                try:
                    alerts = await self._alerting.check_rpo_compliance(db)
                    if alerts:
                        logger.warning(
                            "RPO compliance check created %d alerts", len(alerts)
                        )
                    self._last_rpo_check = now
                except Exception:
                    logger.exception("RPO compliance check failed")

            # Periodic drift checks (every 30 minutes)
            if (
                self._last_drift_check_at is None
                or (now - self._last_drift_check_at).total_seconds()
                >= DRIFT_CHECK_INTERVAL_SECONDS
            ):
                await self._process_drift_checks(db, now)
                self._last_drift_check_at = now

            # Process due DR test schedules
            await self._process_test_schedules(db, now)

            # Monthly compliance report generation (1st of each month)
            if now.day == 1 and self._last_monthly_report_month != now.month:
                try:
                    await self._generate_monthly_compliance_reports(db)
                    self._last_monthly_report_month = now.month
                except Exception:
                    logger.exception("Monthly compliance report generation failed")

    async def _process_drift_checks(self, db, now: datetime) -> None:
        """Run drift checks for all active applications."""
        try:
            from app.models.application import Application
            from app.services.drift_detector import drift_detector

            result = await db.execute(
                select(Application).where(Application.status == "active")
            )
            active_apps = result.scalars().all()

            for app in active_apps:
                try:
                    drift_check = await drift_detector.check_drift(app.id, db)
                    if drift_check.drifts_found > 0:
                        logger.info(
                            "Scheduled drift check for application %s found %d drift(s)",
                            app.id,
                            drift_check.drifts_found,
                        )

                        # Check for critical drifts and dispatch notification
                        import json

                        drifts = json.loads(drift_check.drifts_json)
                        critical_drifts = [
                            d for d in drifts if d.get("severity") == "critical"
                        ]
                        if critical_drifts:
                            drift_summary = "; ".join(
                                f"{d['category']}: {d['resource_name']}"
                                for d in critical_drifts[:5]
                            )
                            try:
                                await self._dispatcher.dispatch(
                                    event_type="drift_critical",
                                    severity="critical",
                                    payload={
                                        "title": f"Critical drift detected for {app.name}",
                                        "message": (
                                            f"Scheduled drift check for application "
                                            f"'{app.name}' found "
                                            f"{len(critical_drifts)} critical drift(s): "
                                            f"{drift_summary}"
                                        ),
                                        "application_name": app.name,
                                        "drift_count": len(critical_drifts),
                                    },
                                    account_id=app.account_id,
                                    db=db,
                                )
                            except Exception:
                                logger.warning(
                                    "Failed to dispatch drift_critical notification "
                                    "for app %s",
                                    app.id,
                                )
                    else:
                        logger.debug(
                            "Scheduled drift check for application %s: clean",
                            app.id,
                        )
                except Exception:
                    logger.exception(
                        "Scheduled drift check failed for application %s",
                        app.id,
                    )
        except Exception:
            logger.exception("Failed to process drift checks")

    async def _process_test_schedules(self, db, now: datetime) -> None:
        """Query due TestSchedules and trigger sandbox DR tests."""
        try:
            result = await db.execute(
                select(TestSchedule).where(
                    TestSchedule.enabled.is_(True),
                    TestSchedule.next_run_at <= now,
                )
            )
            due_test_schedules = result.scalars().all()

            for schedule in due_test_schedules:
                try:
                    logger.info(
                        "Triggering scheduled DR test for application %s "
                        "(schedule %s, type=%s)",
                        schedule.application_id,
                        schedule.id,
                        schedule.test_type,
                    )

                    await test_manager.run_sandbox_test(
                        schedule.application_id, db
                    )

                    # Update last_run_at and compute next_run_at
                    schedule.last_run_at = now
                    if schedule.schedule_type == "weekly":
                        schedule.next_run_at = now + timedelta(weeks=1)
                    elif schedule.schedule_type == "monthly":
                        schedule.next_run_at = now + timedelta(days=30)
                    elif schedule.schedule_type == "quarterly":
                        schedule.next_run_at = now + timedelta(days=90)
                    else:
                        schedule.next_run_at = now + timedelta(weeks=1)

                    await db.commit()

                    logger.info(
                        "Scheduled DR test triggered for application %s, "
                        "next run at %s",
                        schedule.application_id,
                        schedule.next_run_at,
                    )

                except Exception:
                    logger.exception(
                        "Failed to trigger scheduled DR test for application %s "
                        "(schedule %s)",
                        schedule.application_id,
                        schedule.id,
                    )

        except Exception:
            logger.exception("Failed to process test schedules")

    async def _generate_monthly_compliance_reports(self, db) -> None:
        """Generate monthly compliance reports for all active accounts."""
        from app.models.account import Account
        from app.services.report_generator import report_generator

        result = await db.execute(
            select(Account).where(Account.status == "active")
        )
        accounts = result.scalars().all()

        for account in accounts:
            try:
                report = await report_generator.generate_compliance_report(
                    account.id, db
                )
                logger.info(
                    "Generated monthly compliance report for account %s (report %s)",
                    account.id,
                    report.id,
                )
            except Exception:
                logger.exception(
                    "Failed to generate monthly compliance report for account %s",
                    account.id,
                )

    async def _process_schedule(
        self, schedule: ReplicationSchedule, db
    ) -> None:
        """Take a snapshot, copy cross-region, and apply retention for a schedule."""
        app_id = schedule.application_id
        logger.info("Processing due schedule for application %s", app_id)

        try:
            # Take snapshots
            snapshots = await self._replication.take_snapshot(app_id, db)
            logger.info(
                "Created %d snapshots for application %s",
                len(snapshots), app_id,
            )

            # Copy cross-region if target region is configured
            if schedule.target_region:
                copies = await self._replication.copy_snapshots_cross_region(app_id, db)
                logger.info(
                    "Copied %d snapshots cross-region for application %s",
                    len(copies), app_id,
                )

            # Apply retention policy
            retention_result = await self._retention.apply_retention(app_id, db)
            if retention_result["marked_expired"] > 0:
                logger.info(
                    "Marked %d expired snapshots for application %s",
                    retention_result["marked_expired"], app_id,
                )

            # Update confidence score
            try:
                from app.models.application import Application
                from app.services.confidence_service import confidence_service
                app_result = await db.execute(
                    select(Application).where(Application.id == app_id)
                )
                app = app_result.scalar_one_or_none()
                if app:
                    score = await confidence_service.calculate_readiness(app_id, db)
                    app.confidence_score = score
                    await db.commit()
            except Exception:
                logger.exception("Failed to update confidence score for %s", app_id)

        except Exception as e:
            logger.exception("Snapshot cycle failed for application %s", app_id)
            # Record error on schedule
            schedule.last_error = str(e)
            schedule.status = "error"
            await db.commit()

            # Create alert
            try:
                await self._alerting.create_alert(
                    db=db,
                    severity="critical",
                    title=f"Snapshot failed: application {app_id}",
                    message=f"Scheduled snapshot failed: {e}",
                    app_id=app_id,
                )
            except Exception:
                logger.exception("Failed to create alert for snapshot failure")

            # Dispatch multi-channel notification for snapshot failure
            try:
                from app.models.application import Application

                app_result = await db.execute(
                    select(Application).where(Application.id == app_id)
                )
                app = app_result.scalar_one_or_none()
                if app:
                    await self._dispatcher.dispatch(
                        event_type="snapshot_failed",
                        severity="critical",
                        payload={
                            "title": f"Snapshot failed for {app.name}",
                            "message": (
                                f"Scheduled snapshot cycle for application "
                                f"'{app.name}' failed: {e}"
                            ),
                            "application_name": app.name,
                            "error": str(e),
                        },
                        account_id=app.account_id,
                        db=db,
                    )
            except Exception:
                logger.warning("Failed to dispatch snapshot_failed notification")


# Module-level singleton
snapshot_scheduler = SnapshotScheduler()
