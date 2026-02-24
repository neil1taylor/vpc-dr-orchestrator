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
        name="DR Test App",
        tier="business",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


# ---------------------------------------------------------------------------
# Run DR Test
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_run_dr_test(client: AsyncClient, test_app: Application):
    resp = await client.post(f"/api/v1/tests/{test_app.id}/run")
    assert resp.status_code == 200
    data = resp.json()
    assert data["application_id"] == str(test_app.id)
    assert data["test_type"] == "sandbox"
    assert data["status"] in ("pending", "provisioning", "running", "completed", "failed")
    assert "target_region" in data


@pytest.mark.asyncio
async def test_run_dr_test_app_not_found(client: AsyncClient):
    fake_id = str(uuid.uuid4())
    resp = await client.post(f"/api/v1/tests/{fake_id}/run")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Test History
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_test_history(client: AsyncClient, test_app: Application):
    # Run a test first
    await client.post(f"/api/v1/tests/{test_app.id}/run")

    # Allow the background task a moment to write to DB
    await asyncio.sleep(0.5)

    resp = await client.get(f"/api/v1/tests/{test_app.id}/history")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    assert data[0]["test_type"] == "sandbox"
    assert data[0]["application_id"] == str(test_app.id)


@pytest.mark.asyncio
async def test_get_test_history_empty(client: AsyncClient, test_app: Application):
    resp = await client.get(f"/api/v1/tests/{test_app.id}/history")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 0


@pytest.mark.asyncio
async def test_run_multiple_tests_show_in_history(
    client: AsyncClient, test_app: Application
):
    # Run two tests
    await client.post(f"/api/v1/tests/{test_app.id}/run")
    await client.post(f"/api/v1/tests/{test_app.id}/run")

    # Allow background tasks a moment
    await asyncio.sleep(0.5)

    resp = await client.get(f"/api/v1/tests/{test_app.id}/history")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 2
    # All entries should be test events for this app
    for entry in data:
        assert entry["test_type"] == "sandbox"
        assert entry["application_id"] == str(test_app.id)
