"""Alerting service — create, manage, and check RPO compliance alerts."""

import logging
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.alert import Alert
from app.models.application import Application
from app.models.replication_schedule import ReplicationSchedule
from app.services.notifications import EmailNotificationService

logger = logging.getLogger(__name__)
email_service = EmailNotificationService()


class AlertingService:
    """Manages alert creation, acknowledgement, and resolution."""

    async def create_alert(
        self,
        db: AsyncSession,
        severity: str,
        title: str,
        message: str,
        app_id: UUID | None = None,
    ) -> Alert:
        alert = Alert(
            application_id=app_id,
            severity=severity,
            title=title,
            message=message,
            status="active",
        )
        db.add(alert)
        await db.commit()
        await db.refresh(alert)

        # Send email notification for critical and warning alerts
        if severity in ("critical", "warning"):
            await self._send_alert_email(alert, db)

        return alert

    async def _send_alert_email(self, alert: Alert, db: AsyncSession) -> None:
        """Send email notification for an alert."""
        try:
            if alert.application_id:
                # Look up the application to get the account_id
                app_result = await db.execute(
                    select(Application).where(Application.id == alert.application_id)
                )
                app = app_result.scalar_one_or_none()
                if app:
                    recipients = await email_service.get_account_recipients(
                        app.account_id, db
                    )
                else:
                    recipients = []
            else:
                recipients = []

            if recipients:
                sent = await email_service.send_from_template(
                    "alert_created",
                    recipients,
                    severity=alert.severity.upper(),
                    title=alert.title,
                    message=alert.message,
                )
                if sent:
                    alert.notification_sent = True
                    await db.commit()
        except Exception:
            logger.exception("Failed to send alert email for alert %s", alert.id)

    async def list_alerts(
        self,
        db: AsyncSession,
        status: str | None = None,
        severity: str | None = None,
        application_id: UUID | None = None,
    ) -> list[Alert]:
        stmt = select(Alert).order_by(Alert.created_at.desc())
        if status:
            stmt = stmt.where(Alert.status == status)
        if severity:
            stmt = stmt.where(Alert.severity == severity)
        if application_id:
            stmt = stmt.where(Alert.application_id == application_id)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def acknowledge_alert(
        self, alert_id: UUID, user_id: UUID, db: AsyncSession
    ) -> Alert | None:
        result = await db.execute(select(Alert).where(Alert.id == alert_id))
        alert = result.scalar_one_or_none()
        if not alert:
            return None
        alert.status = "acknowledged"
        alert.acknowledged_by = user_id
        await db.commit()
        await db.refresh(alert)
        return alert

    async def resolve_alert(self, alert_id: UUID, db: AsyncSession) -> Alert | None:
        result = await db.execute(select(Alert).where(Alert.id == alert_id))
        alert = result.scalar_one_or_none()
        if not alert:
            return None
        alert.status = "resolved"
        await db.commit()
        await db.refresh(alert)
        return alert

    async def check_rpo_compliance(self, db: AsyncSession) -> list[Alert]:
        result = await db.execute(select(Application))
        apps = result.scalars().all()

        now = datetime.now(UTC)
        alerts_created: list[Alert] = []

        for app in apps:
            sched_result = await db.execute(
                select(ReplicationSchedule).where(
                    ReplicationSchedule.application_id == app.id
                )
            )
            schedule = sched_result.scalar_one_or_none()

            if not schedule:
                alert = await self.create_alert(
                    db=db,
                    severity="warning",
                    title=f"No replication schedule: {app.name}",
                    message=f"Application '{app.name}' has no replication schedule configured.",
                    app_id=app.id,
                )
                alerts_created.append(alert)
                continue

            if not schedule.last_snapshot_at:
                alert = await self.create_alert(
                    db=db,
                    severity="warning",
                    title=f"No snapshots taken: {app.name}",
                    message=(
                        f"Application '{app.name}' has a schedule "
                        f"but no snapshots have been taken."
                    ),
                    app_id=app.id,
                )
                alerts_created.append(alert)
                continue

            last_snap = schedule.last_snapshot_at
            if last_snap.tzinfo is None:
                last_snap = last_snap.replace(tzinfo=UTC)
            hours_since = (now - last_snap).total_seconds() / 3600

            if hours_since > schedule.rpo_target_hours:
                alert = await self.create_alert(
                    db=db,
                    severity="critical",
                    title=f"RPO violation: {app.name}",
                    message=(
                        f"Application '{app.name}' last snapshot was {hours_since:.1f}h ago, "
                        f"exceeding RPO target of {schedule.rpo_target_hours}h."
                    ),
                    app_id=app.id,
                )
                alerts_created.append(alert)
            elif hours_since > schedule.rpo_target_hours * 0.8:
                alert = await self.create_alert(
                    db=db,
                    severity="warning",
                    title=f"RPO at risk: {app.name}",
                    message=(
                        f"Application '{app.name}' last snapshot was {hours_since:.1f}h ago, "
                        f"approaching RPO target of {schedule.rpo_target_hours}h."
                    ),
                    app_id=app.id,
                )
                alerts_created.append(alert)

        return alerts_created
