"""Email notification service — async SMTP-based alerts with business-language templates."""

import json
import logging

import aiosmtplib
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.account import Account

logger = logging.getLogger(__name__)

# Business-language email templates
TEMPLATES = {
    "rpo_violation": {
        "subject": "DR Alert: RPO Violation — {app_name}",
        "body": """
Your application "{app_name}" has exceeded its Recovery Point Objective.

Current Status:
- Last successful snapshot: {last_snapshot}
- RPO target: {rpo_target}h
- Time since last snapshot: {hours_since:.1f}h

This means your potential data loss window exceeds your configured threshold.

Recommended Action:
Take an immediate snapshot and verify your replication schedule is active.

— DR Orchestrator
""",
    },
    "recovery_started": {
        "subject": "DR Alert: Recovery Initiated — {app_name}",
        "body": """
A disaster recovery operation has been initiated for "{app_name}".

Details:
- Event type: {event_type}
- Target region: {target_region}
- Initiated by: {initiated_by}

You will receive updates as the recovery progresses.

— DR Orchestrator
""",
    },
    "recovery_completed": {
        "subject": "DR Alert: Recovery Complete — {app_name}",
        "body": """
The disaster recovery operation for "{app_name}" has completed successfully.

Details:
- Target region: {target_region}
- Duration: {duration}

All services are now running in the target environment.

— DR Orchestrator
""",
    },
    "recovery_failed": {
        "subject": "DR Alert: Recovery Failed — {app_name}",
        "body": """
The disaster recovery operation for "{app_name}" has failed.

Error: {error_message}

Please review the recovery log and take corrective action.

— DR Orchestrator
""",
    },
    "test_email": {
        "subject": "DR Orchestrator — Test Notification",
        "body": """
This is a test notification from DR Orchestrator.

If you received this email, your notification settings are configured correctly.

— DR Orchestrator
""",
    },
    "alert_created": {
        "subject": "DR Alert [{severity}]: {title}",
        "body": """
A new alert has been created:

Severity: {severity}
Title: {title}

{message}

— DR Orchestrator
""",
    },
    "failback_completed": {
        "subject": "DR Alert: Failback Complete — {app_name}",
        "body": """
The failback operation for "{app_name}" has completed successfully.

Services have been restored to the source region ({source_region}).

Duration: {duration}

— DR Orchestrator
""",
    },
}


class EmailNotificationService:
    """Sends email notifications using async SMTP (aiosmtplib)."""

    def __init__(self):
        self.smtp_host = settings.smtp_host
        self.smtp_port = settings.smtp_port
        self.smtp_username = settings.smtp_username
        self.smtp_password = settings.smtp_password
        self.smtp_from = settings.smtp_from
        self.smtp_use_tls = settings.smtp_use_tls

    async def _send_email(self, to_addresses: list[str], subject: str, body: str) -> bool:
        """Send an email via async SMTP. Returns True on success."""
        if not self.smtp_host or not to_addresses:
            logger.warning("SMTP not configured or no recipients — skipping email")
            return False

        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = self.smtp_from or self.smtp_username
        msg["To"] = ", ".join(to_addresses)
        msg.attach(MIMEText(body, "plain"))

        try:
            smtp = aiosmtplib.SMTP(
                hostname=self.smtp_host,
                port=self.smtp_port,
                start_tls=self.smtp_use_tls,
            )
            await smtp.connect()

            if self.smtp_username and self.smtp_password:
                await smtp.login(self.smtp_username, self.smtp_password)

            await smtp.sendmail(
                msg["From"], to_addresses, msg.as_string()
            )
            await smtp.quit()
            logger.info("Email sent to %s: %s", to_addresses, subject)
            return True
        except Exception:
            logger.exception("Failed to send email to %s", to_addresses)
            return False

    async def send_from_template(
        self,
        template_name: str,
        to_addresses: list[str],
        **kwargs: str,
    ) -> bool:
        """Send an email using a named template with variable substitution."""
        template = TEMPLATES.get(template_name)
        if not template:
            logger.error("Unknown email template: %s", template_name)
            return False

        subject = template["subject"].format(**kwargs)
        body = template["body"].format(**kwargs)
        return await self._send_email(to_addresses, subject, body)

    async def get_account_recipients(
        self, account_id, db: AsyncSession
    ) -> list[str]:
        """Load notification email recipients for an account."""
        result = await db.execute(select(Account).where(Account.id == account_id))
        account = result.scalar_one_or_none()
        if not account or not account.notification_emails:
            return []
        try:
            return json.loads(account.notification_emails)
        except (json.JSONDecodeError, TypeError):
            return []

    async def send_test_email(self, to_address: str) -> bool:
        """Send a test email to verify configuration."""
        return await self.send_from_template("test_email", [to_address])
