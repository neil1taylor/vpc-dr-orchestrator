import json
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Test Account",
        ibm_cloud_account_id=f"test-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="encrypted",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


# ---------------------------------------------------------------------------
# Create Integration
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_slack_integration(client: AsyncClient, account: Account):
    resp = await client.post(
        "/api/v1/integrations",
        json={
            "account_id": str(account.id),
            "integration_type": "slack",
            "config_json": json.dumps(
                {"webhook_url": "https://hooks.slack.com/test", "channel": "#alerts"}
            ),
            "name": "Slack Alerts",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["integration_type"] == "slack"
    assert data["name"] == "Slack Alerts"
    assert data["status"] == "active"
    assert data["account_id"] == str(account.id)
    assert "id" in data


@pytest.mark.asyncio
async def test_create_pagerduty_integration(client: AsyncClient, account: Account):
    resp = await client.post(
        "/api/v1/integrations",
        json={
            "account_id": str(account.id),
            "integration_type": "pagerduty",
            "config_json": json.dumps({"routing_key": "abc123"}),
            "name": "PagerDuty On-Call",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["integration_type"] == "pagerduty"
    assert data["name"] == "PagerDuty On-Call"


@pytest.mark.asyncio
async def test_create_integration_invalid_type(client: AsyncClient, account: Account):
    resp = await client.post(
        "/api/v1/integrations",
        json={
            "account_id": str(account.id),
            "integration_type": "email",
            "config_json": "{}",
            "name": "Bad Type",
        },
    )
    assert resp.status_code == 400
    assert "integration_type" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_create_integration_invalid_config_json(client: AsyncClient, account: Account):
    resp = await client.post(
        "/api/v1/integrations",
        json={
            "account_id": str(account.id),
            "integration_type": "slack",
            "config_json": "not-valid-json{{{",
            "name": "Bad Config",
        },
    )
    assert resp.status_code == 400
    assert "config_json" in resp.json()["detail"].lower()


# ---------------------------------------------------------------------------
# List Integrations
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_integrations(client: AsyncClient, account: Account):
    # Create two integrations
    for name in ("Int A", "Int B"):
        await client.post(
            "/api/v1/integrations",
            json={
                "account_id": str(account.id),
                "integration_type": "slack",
                "config_json": json.dumps({"webhook_url": "https://hooks.slack.com/test"}),
                "name": name,
            },
        )

    resp = await client.get("/api/v1/integrations")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 2


@pytest.mark.asyncio
async def test_list_integrations_filter_by_account(client: AsyncClient, account: Account):
    # Create an integration
    await client.post(
        "/api/v1/integrations",
        json={
            "account_id": str(account.id),
            "integration_type": "webhook",
            "config_json": json.dumps({"url": "https://example.com/hook"}),
            "name": "Webhook",
        },
    )

    resp = await client.get(
        "/api/v1/integrations",
        params={"account_id": str(account.id)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 1
    assert all(d["account_id"] == str(account.id) for d in data)


# ---------------------------------------------------------------------------
# Get / Delete Integration
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_integration(client: AsyncClient, account: Account):
    create_resp = await client.post(
        "/api/v1/integrations",
        json={
            "account_id": str(account.id),
            "integration_type": "slack",
            "config_json": json.dumps({"webhook_url": "https://hooks.slack.com/test"}),
            "name": "Slack Get",
        },
    )
    integration_id = create_resp.json()["id"]

    resp = await client.get(f"/api/v1/integrations/{integration_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == integration_id
    assert resp.json()["name"] == "Slack Get"


@pytest.mark.asyncio
async def test_get_integration_not_found(client: AsyncClient):
    fake_id = str(uuid.uuid4())
    resp = await client.get(f"/api/v1/integrations/{fake_id}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_integration(client: AsyncClient, account: Account):
    create_resp = await client.post(
        "/api/v1/integrations",
        json={
            "account_id": str(account.id),
            "integration_type": "slack",
            "config_json": json.dumps({"webhook_url": "https://hooks.slack.com/test"}),
            "name": "To Delete",
        },
    )
    integration_id = create_resp.json()["id"]

    resp = await client.delete(f"/api/v1/integrations/{integration_id}")
    assert resp.status_code == 204

    # Verify gone
    resp = await client.get(f"/api/v1/integrations/{integration_id}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_integration_not_found(client: AsyncClient):
    fake_id = str(uuid.uuid4())
    resp = await client.delete(f"/api/v1/integrations/{fake_id}")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Notification Rules
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_notification_rule(client: AsyncClient, account: Account):
    # First create an integration
    create_resp = await client.post(
        "/api/v1/integrations",
        json={
            "account_id": str(account.id),
            "integration_type": "slack",
            "config_json": json.dumps({"webhook_url": "https://hooks.slack.com/test"}),
            "name": "Slack for Rules",
        },
    )
    integration_id = create_resp.json()["id"]

    resp = await client.post(
        f"/api/v1/integrations/{integration_id}/rules",
        json={
            "account_id": str(account.id),
            "event_types_json": json.dumps(["alert_created", "recovery_started"]),
            "severity_filter": "critical",
            "enabled": True,
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["integration_id"] == integration_id
    assert data["account_id"] == str(account.id)
    assert data["severity_filter"] == "critical"
    assert data["enabled"] is True


@pytest.mark.asyncio
async def test_create_notification_rule_invalid_event_types(
    client: AsyncClient, account: Account
):
    create_resp = await client.post(
        "/api/v1/integrations",
        json={
            "account_id": str(account.id),
            "integration_type": "pagerduty",
            "config_json": json.dumps({"routing_key": "key123"}),
            "name": "PD Rules",
        },
    )
    integration_id = create_resp.json()["id"]

    resp = await client.post(
        f"/api/v1/integrations/{integration_id}/rules",
        json={
            "account_id": str(account.id),
            "event_types_json": "not-valid-json",
            "enabled": True,
        },
    )
    assert resp.status_code == 400
    assert "event_types_json" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_list_notification_rules(client: AsyncClient, account: Account):
    # Create integration and rule
    create_resp = await client.post(
        "/api/v1/integrations",
        json={
            "account_id": str(account.id),
            "integration_type": "slack",
            "config_json": json.dumps({"webhook_url": "https://hooks.slack.com/test"}),
            "name": "Slack List Rules",
        },
    )
    integration_id = create_resp.json()["id"]

    await client.post(
        f"/api/v1/integrations/{integration_id}/rules",
        json={
            "account_id": str(account.id),
            "event_types_json": json.dumps(["alert_created"]),
            "enabled": True,
        },
    )

    resp = await client.get(f"/api/v1/integrations/{integration_id}/rules")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 1
    assert data[0]["integration_id"] == integration_id


# ---------------------------------------------------------------------------
# Test Integration Connectivity
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_test_integration(client: AsyncClient, account: Account):
    create_resp = await client.post(
        "/api/v1/integrations",
        json={
            "account_id": str(account.id),
            "integration_type": "slack",
            "config_json": json.dumps({"webhook_url": "https://hooks.slack.com/test"}),
            "name": "Slack Test",
        },
    )
    integration_id = create_resp.json()["id"]

    resp = await client.post(f"/api/v1/integrations/{integration_id}/test")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] in ("success", "failed")
    assert "message" in data
