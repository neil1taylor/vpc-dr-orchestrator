import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import Tenant


@pytest.fixture
async def tenant(db_session: AsyncSession) -> Tenant:
    t = Tenant(
        name="Test Tenant",
        slug=f"test-{uuid.uuid4().hex[:8]}",
        tenant_type="direct",
        status="active",
    )
    db_session.add(t)
    await db_session.flush()
    return t


# ---------------------------------------------------------------------------
# Create API Key
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_api_key(client: AsyncClient, tenant: Tenant):
    resp = await client.post(
        "/api/v1/api-keys",
        json={
            "tenant_id": str(tenant.id),
            "name": "My Key",
            "scopes": ["read:applications", "write:recovery"],
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "My Key"
    assert data["status"] == "active"
    assert data["tenant_id"] == str(tenant.id)
    assert "raw_key" in data
    assert data["raw_key"].startswith("drk_")
    assert data["key_prefix"] == data["raw_key"][:8]
    assert data["scopes"] == ["read:applications", "write:recovery"]


@pytest.mark.asyncio
async def test_create_api_key_no_scopes(client: AsyncClient, tenant: Tenant):
    resp = await client.post(
        "/api/v1/api-keys",
        json={
            "tenant_id": str(tenant.id),
            "name": "Empty Scopes Key",
            "scopes": [],
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["scopes"] == []
    assert data["raw_key"].startswith("drk_")


# ---------------------------------------------------------------------------
# List API Keys
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_api_keys(client: AsyncClient, tenant: Tenant):
    # Create two keys
    for name in ("Key A", "Key B"):
        await client.post(
            "/api/v1/api-keys",
            json={
                "tenant_id": str(tenant.id),
                "name": name,
                "scopes": ["read:applications"],
            },
        )

    resp = await client.get(
        "/api/v1/api-keys",
        params={"tenant_id": str(tenant.id)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 2
    # raw_key must NOT be shown in the list response
    for key_item in data:
        assert "raw_key" not in key_item
        assert "key_prefix" in key_item
        assert key_item["tenant_id"] == str(tenant.id)


# ---------------------------------------------------------------------------
# Revoke API Key
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_revoke_api_key(client: AsyncClient, tenant: Tenant):
    create_resp = await client.post(
        "/api/v1/api-keys",
        json={
            "tenant_id": str(tenant.id),
            "name": "Revoke Me",
            "scopes": [],
        },
    )
    key_id = create_resp.json()["id"]

    resp = await client.post(f"/api/v1/api-keys/{key_id}/revoke")
    assert resp.status_code == 200
    data = resp.json()
    assert data["message"] == "API key revoked"

    # Verify the key now shows as revoked in the list
    list_resp = await client.get(
        "/api/v1/api-keys",
        params={"tenant_id": str(tenant.id)},
    )
    revoked_keys = [
        k for k in list_resp.json() if k["id"] == key_id
    ]
    assert len(revoked_keys) == 1
    assert revoked_keys[0]["status"] == "revoked"


@pytest.mark.asyncio
async def test_revoke_api_key_not_found(client: AsyncClient):
    fake_id = str(uuid.uuid4())
    resp = await client.post(f"/api/v1/api-keys/{fake_id}/revoke")
    assert resp.status_code == 404
