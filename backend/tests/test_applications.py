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


@pytest.mark.asyncio
async def test_create_application(client: AsyncClient, account: Account):
    resp = await client.post(
        "/api/v1/applications",
        json={
            "name": "My App",
            "description": "Test app",
            "tier": "essential",
            "source_region": "us-south",
            "target_region": "us-east",
            "account_id": str(account.id),
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "My App"
    assert data["tier"] == "essential"
    assert data["account_id"] == str(account.id)
    assert data["confidence_score"] == 0


@pytest.mark.asyncio
async def test_list_applications(client: AsyncClient, account: Account):
    # Create two apps
    for name in ["App A", "App B"]:
        await client.post(
            "/api/v1/applications",
            json={
                "name": name,
                "tier": "business",
                "source_region": "us-south",
                "target_region": "eu-gb",
                "account_id": str(account.id),
            },
        )

    resp = await client.get("/api/v1/applications")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 2
    assert len(data["items"]) >= 2
    assert data["page"] == 1


@pytest.mark.asyncio
async def test_get_application(client: AsyncClient, account: Account):
    create_resp = await client.post(
        "/api/v1/applications",
        json={
            "name": "Detail App",
            "tier": "critical",
            "source_region": "us-south",
            "target_region": "eu-de",
            "account_id": str(account.id),
        },
    )
    app_id = create_resp.json()["id"]

    resp = await client.get(f"/api/v1/applications/{app_id}")
    assert resp.status_code == 200
    assert resp.json()["name"] == "Detail App"


@pytest.mark.asyncio
async def test_get_application_not_found(client: AsyncClient):
    fake_id = str(uuid.uuid4())
    resp = await client.get(f"/api/v1/applications/{fake_id}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_update_application(client: AsyncClient, account: Account):
    create_resp = await client.post(
        "/api/v1/applications",
        json={
            "name": "Original",
            "tier": "essential",
            "source_region": "us-south",
            "target_region": "us-east",
            "account_id": str(account.id),
        },
    )
    app_id = create_resp.json()["id"]

    resp = await client.patch(
        f"/api/v1/applications/{app_id}",
        json={"name": "Updated", "tier": "business"},
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "Updated"
    assert resp.json()["tier"] == "business"


@pytest.mark.asyncio
async def test_delete_application(client: AsyncClient, account: Account):
    create_resp = await client.post(
        "/api/v1/applications",
        json={
            "name": "To Delete",
            "tier": "essential",
            "source_region": "us-south",
            "target_region": "us-east",
            "account_id": str(account.id),
        },
    )
    app_id = create_resp.json()["id"]

    resp = await client.delete(f"/api/v1/applications/{app_id}")
    assert resp.status_code == 200
    assert resp.json()["message"] == "Application deleted"

    # Verify gone
    resp = await client.get(f"/api/v1/applications/{app_id}")
    assert resp.status_code == 404
