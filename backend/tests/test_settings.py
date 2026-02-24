import uuid

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_connect_account(client: AsyncClient):
    account_id = f"acct-{uuid.uuid4().hex[:8]}"
    resp = await client.post(
        "/api/v1/settings/accounts",
        json={
            "name": "My IBM Account",
            "ibm_cloud_account_id": account_id,
            "api_key": "test-api-key-12345",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "My IBM Account"
    assert data["ibm_cloud_account_id"] == account_id
    assert data["status"] == "active"
    assert "encrypted_api_key" not in data
    assert "api_key" not in data


@pytest.mark.asyncio
async def test_list_accounts(client: AsyncClient):
    account_id = f"acct-{uuid.uuid4().hex[:8]}"
    await client.post(
        "/api/v1/settings/accounts",
        json={
            "name": "List Test",
            "ibm_cloud_account_id": account_id,
            "api_key": "key",
        },
    )

    resp = await client.get("/api/v1/settings/accounts")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) >= 1


@pytest.mark.asyncio
async def test_duplicate_account_rejected(client: AsyncClient):
    account_id = f"acct-{uuid.uuid4().hex[:8]}"
    payload = {
        "name": "Dup Test",
        "ibm_cloud_account_id": account_id,
        "api_key": "key",
    }

    resp1 = await client.post("/api/v1/settings/accounts", json=payload)
    assert resp1.status_code == 201

    resp2 = await client.post("/api/v1/settings/accounts", json=payload)
    assert resp2.status_code == 409


@pytest.mark.asyncio
async def test_list_regions(client: AsyncClient):
    resp = await client.get("/api/v1/settings/regions")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 6
    names = [r["name"] for r in data]
    assert "us-south" in names
    assert "eu-gb" in names
