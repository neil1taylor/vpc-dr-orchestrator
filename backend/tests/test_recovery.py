import asyncio
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application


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


@pytest.fixture
async def test_app(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="Recovery Test App",
        tier="business",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.mark.asyncio
async def test_initiate_recovery(client: AsyncClient, test_app: Application):
    resp = await client.post(
        "/api/v1/recovery",
        json={
            "application_id": str(test_app.id),
            "event_type": "failover",
            "target_region": "us-east",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["application_id"] == str(test_app.id)
    assert data["event_type"] == "failover"
    assert data["status"] == "running"
    assert data["progress_pct"] >= 0


@pytest.mark.asyncio
async def test_get_recovery_status(client: AsyncClient, test_app: Application):
    create_resp = await client.post(
        "/api/v1/recovery",
        json={
            "application_id": str(test_app.id),
            "event_type": "failover",
            "target_region": "us-east",
        },
    )
    event_id = create_resp.json()["id"]

    # Give it a moment to progress
    await asyncio.sleep(0.5)

    resp = await client.get(f"/api/v1/recovery/{event_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == event_id
    # Recovery may fail validation (no snapshots) or succeed — both are valid
    assert data["status"] in ("running", "completed", "failed")


@pytest.mark.asyncio
async def test_list_recovery_events(client: AsyncClient, test_app: Application):
    # Initiate a recovery
    await client.post(
        "/api/v1/recovery",
        json={
            "application_id": str(test_app.id),
            "event_type": "test",
            "target_region": "us-east",
        },
    )

    resp = await client.get("/api/v1/recovery")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1
    assert len(data["items"]) >= 1


@pytest.mark.asyncio
async def test_list_recovery_events_filter_by_app(
    client: AsyncClient, test_app: Application
):
    await client.post(
        "/api/v1/recovery",
        json={
            "application_id": str(test_app.id),
            "event_type": "failover",
            "target_region": "us-east",
        },
    )

    resp = await client.get(
        "/api/v1/recovery", params={"application_id": str(test_app.id)}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert all(
        item["application_id"] == str(test_app.id) for item in data["items"]
    )


@pytest.mark.asyncio
async def test_cancel_recovery(client: AsyncClient, test_app: Application):
    create_resp = await client.post(
        "/api/v1/recovery",
        json={
            "application_id": str(test_app.id),
            "event_type": "failover",
            "target_region": "us-east",
        },
    )
    event_id = create_resp.json()["id"]

    resp = await client.post(f"/api/v1/recovery/{event_id}/cancel")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "failed"
    assert "cancelled" in data["error_message"].lower()


@pytest.mark.asyncio
async def test_recovery_not_found(client: AsyncClient):
    fake_id = str(uuid.uuid4())
    resp = await client.get(f"/api/v1/recovery/{fake_id}")
    assert resp.status_code == 404
