"""Integrations endpoints — Slack, PagerDuty, and webhook notification integrations."""

import json
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.integration import Integration
from app.models.notification_rule import NotificationRule
from app.schemas.integration import (
    IntegrationCreate,
    IntegrationResponse,
    IntegrationTestRequest,
    IntegrationTestResponse,
    NotificationRuleCreate,
    NotificationRuleResponse,
)
from app.services.notification import NotificationDispatcher

router = APIRouter(prefix="/integrations", tags=["integrations"])
dispatcher = NotificationDispatcher()


@router.get("", response_model=list[IntegrationResponse])
async def list_integrations(
    account_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
):
    """List all integrations, optionally filtered by account."""
    stmt = select(Integration).order_by(Integration.created_at.desc())
    if account_id:
        stmt = stmt.where(Integration.account_id == account_id)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("", response_model=IntegrationResponse, status_code=201)
async def create_integration(
    payload: IntegrationCreate,
    db: AsyncSession = Depends(get_db),
):
    """Create a new integration (Slack, PagerDuty, or webhook)."""
    if payload.integration_type not in ("slack", "pagerduty", "webhook", "servicenow"):
        raise HTTPException(
            status_code=400,
            detail="integration_type must be one of: slack, pagerduty, webhook, servicenow",
        )

    # Validate config JSON is parseable
    try:
        json.loads(payload.config_json)
    except (json.JSONDecodeError, TypeError):
        raise HTTPException(status_code=400, detail="config_json must be valid JSON")

    integration = Integration(
        account_id=payload.account_id,
        integration_type=payload.integration_type,
        config_json=payload.config_json,
        name=payload.name,
    )
    db.add(integration)
    await db.commit()
    await db.refresh(integration)
    return integration


@router.get("/{integration_id}", response_model=IntegrationResponse)
async def get_integration(
    integration_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get a single integration by ID."""
    result = await db.execute(
        select(Integration).where(Integration.id == integration_id)
    )
    integration = result.scalar_one_or_none()
    if not integration:
        raise HTTPException(status_code=404, detail="Integration not found")
    return integration


@router.delete("/{integration_id}", status_code=204)
async def delete_integration(
    integration_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Delete an integration and its associated notification rules."""
    result = await db.execute(
        select(Integration).where(Integration.id == integration_id)
    )
    integration = result.scalar_one_or_none()
    if not integration:
        raise HTTPException(status_code=404, detail="Integration not found")

    # Delete associated rules first
    rules_result = await db.execute(
        select(NotificationRule).where(NotificationRule.integration_id == integration_id)
    )
    for rule in rules_result.scalars().all():
        await db.delete(rule)

    await db.delete(integration)
    await db.commit()


# --- Notification Rules ---


@router.get("/{integration_id}/rules", response_model=list[NotificationRuleResponse])
async def list_notification_rules(
    integration_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """List notification rules for an integration."""
    # Verify integration exists
    int_result = await db.execute(
        select(Integration).where(Integration.id == integration_id)
    )
    if not int_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Integration not found")

    result = await db.execute(
        select(NotificationRule)
        .where(NotificationRule.integration_id == integration_id)
        .order_by(NotificationRule.created_at.desc())
    )
    return result.scalars().all()


@router.post(
    "/{integration_id}/rules",
    response_model=NotificationRuleResponse,
    status_code=201,
)
async def create_notification_rule(
    integration_id: UUID,
    payload: NotificationRuleCreate,
    db: AsyncSession = Depends(get_db),
):
    """Create a notification rule for an integration."""
    # Verify integration exists
    int_result = await db.execute(
        select(Integration).where(Integration.id == integration_id)
    )
    if not int_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Integration not found")

    # Validate event_types_json
    try:
        event_types = json.loads(payload.event_types_json)
        if not isinstance(event_types, list):
            raise ValueError
    except (json.JSONDecodeError, TypeError, ValueError):
        raise HTTPException(
            status_code=400, detail="event_types_json must be a valid JSON array"
        )

    rule = NotificationRule(
        account_id=payload.account_id,
        integration_id=integration_id,
        event_types_json=payload.event_types_json,
        severity_filter=payload.severity_filter,
        enabled=payload.enabled,
    )
    db.add(rule)
    await db.commit()
    await db.refresh(rule)
    return rule


# --- Test Integration ---


@router.post(
    "/{integration_id}/test",
    response_model=IntegrationTestResponse,
)
async def test_integration(
    integration_id: UUID,
    payload: IntegrationTestRequest | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Send a test notification to verify integration connectivity."""
    result = await db.execute(
        select(Integration).where(Integration.id == integration_id)
    )
    integration = result.scalar_one_or_none()
    if not integration:
        raise HTTPException(status_code=404, detail="Integration not found")

    try:
        config = json.loads(integration.config_json)
    except (json.JSONDecodeError, TypeError):
        config = {}

    test_message = payload.message if payload else "Test notification from DR Orchestrator"
    test_payload = {
        "title": "Integration Test",
        "message": test_message,
        "severity": "info",
    }

    success = False

    if integration.integration_type == "slack":
        webhook_url = config.get("webhook_url", "")
        blocks = dispatcher._build_slack_blocks(
            "test", "info", test_payload, config.get("channel", "")
        )
        success = await dispatcher.send_slack(webhook_url, test_message, blocks)

    elif integration.integration_type == "pagerduty":
        routing_key = config.get("routing_key", "")
        success = await dispatcher.send_pagerduty(routing_key, "trigger", test_payload)

    elif integration.integration_type == "servicenow":
        success = await dispatcher.send_servicenow_incident(config, {
            "event_type": "test",
            "severity": "info",
            **test_payload,
        })

    elif integration.integration_type == "webhook":
        url = config.get("url", "")
        success = await dispatcher.send_webhook(url, test_payload)

    if success:
        return IntegrationTestResponse(
            status="success", message=f"Test notification sent via {integration.integration_type}"
        )
    return IntegrationTestResponse(
        status="failed",
        message=(
            f"Failed to send test notification via "
            f"{integration.integration_type} — check configuration"
        ),
    )
