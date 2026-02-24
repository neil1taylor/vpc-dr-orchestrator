"""Multi-channel notification dispatcher — Slack, PagerDuty, ServiceNow, and generic webhooks."""

import json
import logging
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.integration import Integration
from app.models.notification_rule import NotificationRule
from app.providers.servicenow import ServiceNowProvider

logger = logging.getLogger(__name__)

# Timeout for outbound HTTP calls (seconds)
HTTP_TIMEOUT = 10.0


class NotificationDispatcher:
    """Finds matching notification rules and dispatches to each integration."""

    async def dispatch(
        self,
        event_type: str,
        severity: str,
        payload: dict,
        account_id: UUID,
        db: AsyncSession,
    ) -> list[dict]:
        """Dispatch a notification to all matching integrations for the account.

        Returns a list of result dicts: {"integration_id", "status", "detail"}.
        """
        # Fetch all enabled rules for this account
        stmt = (
            select(NotificationRule)
            .where(NotificationRule.account_id == account_id)
            .where(NotificationRule.enabled.is_(True))
        )
        result = await db.execute(stmt)
        rules = list(result.scalars().all())

        results: list[dict] = []

        for rule in rules:
            # Check event type match
            try:
                event_types = json.loads(rule.event_types_json)
            except (json.JSONDecodeError, TypeError):
                event_types = []

            if event_type not in event_types:
                continue

            # Check severity filter
            if rule.severity_filter and rule.severity_filter != severity:
                continue

            # Load the integration
            int_result = await db.execute(
                select(Integration).where(
                    Integration.id == rule.integration_id,
                    Integration.status == "active",
                )
            )
            integration = int_result.scalar_one_or_none()
            if not integration:
                continue

            # Dispatch based on type
            try:
                config = json.loads(integration.config_json)
            except (json.JSONDecodeError, TypeError):
                config = {}

            success = False
            detail = ""

            if integration.integration_type == "slack":
                webhook_url = config.get("webhook_url", "")
                channel = config.get("channel", "")
                blocks = self._build_slack_blocks(event_type, severity, payload, channel)
                message = f"[{severity.upper()}] {event_type}: {payload.get('title', '')}"
                success = await self.send_slack(webhook_url, message, blocks)
                detail = "Slack message sent" if success else "Slack delivery failed"

            elif integration.integration_type == "pagerduty":
                routing_key = config.get("routing_key", "")
                event_action = "trigger" if severity in ("critical", "warning") else "resolve"
                success = await self.send_pagerduty(routing_key, event_action, payload)
                detail = "PagerDuty event sent" if success else "PagerDuty delivery failed"

            elif integration.integration_type == "servicenow":
                snow_event_data = {
                    "event_type": event_type,
                    "severity": severity,
                    **payload,
                }
                # Event-specific ServiceNow mapping:
                # - failover_started  -> change request (planned DR operation)
                # - failover_completed -> update incident to resolved
                # - failover_failed   -> high-urgency incident
                # - everything else   -> standard incident
                if event_type == "failover_started":
                    success = await self.send_servicenow_change_request(
                        config, snow_event_data
                    )
                    detail = (
                        "ServiceNow change request created"
                        if success
                        else "ServiceNow change request creation failed"
                    )
                elif event_type == "failover_completed":
                    success = await self.send_servicenow_resolve(
                        config, snow_event_data
                    )
                    detail = (
                        "ServiceNow incident resolved"
                        if success
                        else "ServiceNow incident resolution failed"
                    )
                elif event_type == "failover_failed":
                    snow_event_data["severity"] = "critical"
                    success = await self.send_servicenow_incident(
                        config, snow_event_data
                    )
                    detail = (
                        "ServiceNow high-urgency incident created"
                        if success
                        else "ServiceNow incident creation failed"
                    )
                else:
                    success = await self.send_servicenow_incident(
                        config, snow_event_data
                    )
                    detail = (
                        "ServiceNow incident created"
                        if success
                        else "ServiceNow incident creation failed"
                    )

            elif integration.integration_type == "webhook":
                url = config.get("url", "")
                webhook_payload = {
                    "event_type": event_type,
                    "severity": severity,
                    **payload,
                }
                success = await self.send_webhook(url, webhook_payload)
                detail = "Webhook delivered" if success else "Webhook delivery failed"

            results.append(
                {
                    "integration_id": str(integration.id),
                    "status": "success" if success else "failed",
                    "detail": detail,
                }
            )

        return results

    def _build_slack_blocks(
        self,
        event_type: str,
        severity: str,
        payload: dict,
        channel: str,
    ) -> list[dict]:
        """Build Slack Block Kit blocks for a notification."""
        severity_emoji = {
            "critical": ":red_circle:",
            "warning": ":large_orange_circle:",
            "info": ":large_blue_circle:",
        }.get(severity, ":white_circle:")

        title = payload.get("title", event_type)
        message = payload.get("message", "")

        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"{severity_emoji} DR Orchestrator — {title}",
                },
            },
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*Event:*\n{event_type}"},
                    {"type": "mrkdwn", "text": f"*Severity:*\n{severity.upper()}"},
                ],
            },
        ]

        if message:
            blocks.append(
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": message},
                }
            )

        if payload.get("application_name"):
            blocks.append(
                {
                    "type": "context",
                    "elements": [
                        {
                            "type": "mrkdwn",
                            "text": f"Application: *{payload['application_name']}*",
                        }
                    ],
                }
            )

        return blocks

    @staticmethod
    async def send_slack(webhook_url: str, message: str, blocks: list[dict]) -> bool:
        """Send a Slack Block Kit message via incoming webhook.

        Returns True on success.
        """
        if not webhook_url:
            logger.warning("Slack webhook URL not configured — skipping")
            return False

        body: dict = {"text": message, "blocks": blocks}

        try:
            async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
                resp = await client.post(webhook_url, json=body)
                if resp.status_code == 200:
                    logger.info("Slack message sent successfully")
                    return True
                logger.error("Slack webhook returned %s: %s", resp.status_code, resp.text)
                return False
        except Exception:
            logger.exception("Failed to send Slack message")
            return False

    @staticmethod
    async def send_pagerduty(
        routing_key: str, event_action: str, payload: dict
    ) -> bool:
        """Send a PagerDuty Events API v2 event.

        event_action: 'trigger', 'acknowledge', or 'resolve'.
        Returns True on success.
        """
        if not routing_key:
            logger.warning("PagerDuty routing key not configured — skipping")
            return False

        pd_payload = {
            "routing_key": routing_key,
            "event_action": event_action,
            "payload": {
                "summary": payload.get("title", "DR Orchestrator Event"),
                "source": "dr-orchestrator",
                "severity": payload.get("severity", "warning"),
                "custom_details": payload,
            },
        }

        # Include dedup_key for acknowledge/resolve actions
        if payload.get("dedup_key"):
            pd_payload["dedup_key"] = payload["dedup_key"]

        try:
            async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
                resp = await client.post(
                    "https://events.pagerduty.com/v2/enqueue",
                    json=pd_payload,
                )
                if resp.status_code in (200, 202):
                    logger.info("PagerDuty event sent: %s", event_action)
                    return True
                logger.error(
                    "PagerDuty returned %s: %s", resp.status_code, resp.text
                )
                return False
        except Exception:
            logger.exception("Failed to send PagerDuty event")
            return False

    @staticmethod
    async def send_webhook(url: str, payload: dict) -> bool:
        """Send a generic webhook POST with JSON payload.

        Returns True on success (2xx response).
        """
        if not url:
            logger.warning("Webhook URL not configured — skipping")
            return False

        try:
            async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
                resp = await client.post(url, json=payload)
                if 200 <= resp.status_code < 300:
                    logger.info("Webhook delivered to %s", url)
                    return True
                logger.error(
                    "Webhook %s returned %s: %s", url, resp.status_code, resp.text
                )
                return False
        except Exception:
            logger.exception("Failed to send webhook to %s", url)
            return False

    @staticmethod
    async def send_servicenow_incident(config: dict, event_data: dict) -> bool:
        """Create a ServiceNow incident for a DR event.

        ``config`` should contain ``instance_url``, ``username``, ``password``
        (or ``oauth_token``), and optionally ``category``.

        Returns True on success.
        """
        instance_url = config.get("instance_url", "")
        if not instance_url:
            logger.warning("ServiceNow instance URL not configured — skipping")
            return False

        provider = ServiceNowProvider(
            instance_url=instance_url,
            username=config.get("username"),
            password=config.get("password"),
            oauth_token=config.get("oauth_token"),
        )

        severity = event_data.get("severity", "info")
        urgency_map = {"critical": 1, "warning": 2, "info": 3}
        urgency = urgency_map.get(severity, 2)

        title = event_data.get("title", event_data.get("event_type", "DR Event"))
        description_parts = [
            f"Event: {event_data.get('event_type', 'unknown')}",
            f"Severity: {severity}",
        ]
        if event_data.get("message"):
            description_parts.append(f"Details: {event_data['message']}")
        if event_data.get("application_name"):
            description_parts.append(f"Application: {event_data['application_name']}")

        try:
            await provider.create_incident(
                short_description=f"[DR Orchestrator] {title}",
                description="\n".join(description_parts),
                urgency=urgency,
                impact=urgency,
                category=config.get("category", "Software"),
            )
            logger.info("ServiceNow incident created for event: %s", title)
            return True
        except Exception:
            logger.exception("Failed to create ServiceNow incident")
            return False

    @staticmethod
    async def send_servicenow_resolve(config: dict, event_data: dict) -> bool:
        """Resolve an open ServiceNow incident related to a DR event.

        Creates a new incident with state=6 (Resolved) if no existing
        ``sys_id`` is known, or updates the existing one.

        ``config`` should contain ``instance_url``, ``username``, ``password``
        (or ``oauth_token``).

        Returns True on success.
        """
        instance_url = config.get("instance_url", "")
        if not instance_url:
            logger.warning("ServiceNow instance URL not configured — skipping")
            return False

        provider = ServiceNowProvider(
            instance_url=instance_url,
            username=config.get("username"),
            password=config.get("password"),
            oauth_token=config.get("oauth_token"),
        )

        title = event_data.get("title", event_data.get("event_type", "DR Recovery Completed"))
        description_parts = [
            f"Event: {event_data.get('event_type', 'unknown')}",
            "Outcome: resolved",
        ]
        if event_data.get("message"):
            description_parts.append(f"Details: {event_data['message']}")
        if event_data.get("application_name"):
            description_parts.append(f"Application: {event_data['application_name']}")

        # If a sys_id for an existing incident is provided, update it
        sys_id = event_data.get("servicenow_sys_id")
        try:
            if sys_id:
                await provider.update_incident(
                    sys_id=sys_id,
                    updates={
                        "state": "6",  # Resolved
                        "close_code": "Solved (Permanently)",
                        "close_notes": (
                            f"[DR Orchestrator] {title} — "
                            + "\n".join(description_parts)
                        ),
                    },
                )
            else:
                # Create a resolved incident so there is a record
                await provider.create_incident(
                    short_description=f"[DR Orchestrator] {title}",
                    description="\n".join(description_parts),
                    urgency=3,
                    impact=3,
                    category=config.get("category", "Software"),
                )
            logger.info("ServiceNow incident resolved for event: %s", title)
            return True
        except Exception:
            logger.exception("Failed to resolve ServiceNow incident")
            return False

    @staticmethod
    async def send_servicenow_change_request(
        config: dict, event_data: dict
    ) -> bool:
        """Create a ServiceNow change request for a planned DR operation.

        ``config`` should contain ``instance_url``, ``username``, ``password``
        (or ``oauth_token``).

        Returns True on success.
        """
        instance_url = config.get("instance_url", "")
        if not instance_url:
            logger.warning("ServiceNow instance URL not configured — skipping")
            return False

        provider = ServiceNowProvider(
            instance_url=instance_url,
            username=config.get("username"),
            password=config.get("password"),
            oauth_token=config.get("oauth_token"),
        )

        title = event_data.get("title", event_data.get("event_type", "DR Operation"))
        description_parts = [
            f"Operation: {event_data.get('event_type', 'unknown')}",
        ]
        if event_data.get("message"):
            description_parts.append(f"Details: {event_data['message']}")
        if event_data.get("application_name"):
            description_parts.append(f"Application: {event_data['application_name']}")

        risk = "moderate"
        if event_data.get("severity") == "critical":
            risk = "high"
        elif event_data.get("severity") == "info":
            risk = "low"

        try:
            await provider.create_change_request(
                short_description=f"[DR Orchestrator] {title}",
                description="\n".join(description_parts),
                type="normal",
                risk=risk,
                impact=2,
            )
            logger.info("ServiceNow change request created for: %s", title)
            return True
        except Exception:
            logger.exception("Failed to create ServiceNow change request")
            return False
