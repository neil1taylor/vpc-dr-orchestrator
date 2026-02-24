import asyncio
import uuid
from unittest.mock import patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.services.discovery import discovery_service

# Use a fresh service instance per test to avoid state leaking
pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def _reset_discovery_service():
    """Clear scan state between tests."""
    discovery_service._scans.clear()


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Discovery Account",
        ibm_cloud_account_id=f"disc-{uuid.uuid4().hex[:8]}",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


async def test_start_scan_returns_scan_id(client: AsyncClient, account: Account):
    resp = await client.post(
        "/api/v1/discovery/scan",
        json={"account_id": str(account.id), "region": "us-south"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "scan_id" in data
    assert data["status"] in ("running", "completed")
    assert data["account_id"] == str(account.id)


async def test_scan_invalid_account_returns_404(client: AsyncClient):
    resp = await client.post(
        "/api/v1/discovery/scan",
        json={"account_id": str(uuid.uuid4()), "region": "us-south"},
    )
    assert resp.status_code == 404


async def test_get_scan_not_found(client: AsyncClient):
    resp = await client.get("/api/v1/discovery/scan/nonexistent-id")
    assert resp.status_code == 404


async def test_scan_completes_with_resources(
    client: AsyncClient, account: Account, db_session: AsyncSession
):
    """Start a scan and poll until completed. Verify resources are stored."""
    from tests.conftest import async_session_test

    # Patch the session factory used by discovery service so it uses our test DB
    with patch("app.services.discovery.async_session_factory", async_session_test):
        resp = await client.post(
            "/api/v1/discovery/scan",
            json={"account_id": str(account.id), "region": "us-south"},
        )
        assert resp.status_code == 200
        scan_id = resp.json()["scan_id"]

        # Poll until completed (timeout after 5 seconds)
        for _ in range(50):
            poll = await client.get(f"/api/v1/discovery/scan/{scan_id}")
            data = poll.json()
            if data["status"] in ("completed", "failed"):
                break
            await asyncio.sleep(0.1)

        assert data["status"] == "completed"
        assert data["resources_found"] > 0
        assert len(data["resources"]) > 0

        # All resources should have the correct account_id
        for r in data["resources"]:
            assert r["account_id"] == str(account.id)


async def test_scan_resources_stored_in_db(
    client: AsyncClient, account: Account, db_session: AsyncSession
):
    """Verify that scanned resources are persisted to the database."""
    from tests.conftest import async_session_test

    with patch("app.services.discovery.async_session_factory", async_session_test):
        resp = await client.post(
            "/api/v1/discovery/scan",
            json={"account_id": str(account.id), "region": "us-south"},
        )
        scan_id = resp.json()["scan_id"]

        for _ in range(50):
            poll = await client.get(f"/api/v1/discovery/scan/{scan_id}")
            if poll.json()["status"] == "completed":
                break
            await asyncio.sleep(0.1)

    # Verify resources are in the DB via the resources API
    resources_resp = await client.get(
        f"/api/v1/resources?account_id={account.id}"
    )
    assert resources_resp.status_code == 200
    data = resources_resp.json()
    assert data["total"] > 0

    # Check variety of resource types
    types = {r["resource_type"] for r in data["items"]}
    assert "vsi" in types or "vpc" in types


async def test_scan_with_vpc_filter(
    client: AsyncClient, account: Account, db_session: AsyncSession
):
    """Scan with a specific vpc_id filter."""
    from tests.conftest import async_session_test

    with patch("app.services.discovery.async_session_factory", async_session_test):
        resp = await client.post(
            "/api/v1/discovery/scan",
            json={
                "account_id": str(account.id),
                "region": "us-south",
                "vpc_id": "nonexistent-vpc",
            },
        )
        scan_id = resp.json()["scan_id"]

        for _ in range(50):
            poll = await client.get(f"/api/v1/discovery/scan/{scan_id}")
            if poll.json()["status"] in ("completed", "failed"):
                break
            await asyncio.sleep(0.1)

        # Should complete (may have 0 or some resources depending on filter)
        assert poll.json()["status"] == "completed"
