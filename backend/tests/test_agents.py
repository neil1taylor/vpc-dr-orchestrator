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


async def _register_agent(client: AsyncClient, account: Account) -> dict:
    """Helper to register an agent and return the response data."""
    resp = await client.post(
        "/api/v1/agents/register",
        json={
            "vsi_id": f"vsi-{uuid.uuid4().hex[:8]}",
            "region": "us-south",
            "account_id": str(account.id),
            "capabilities": ["snapshot", "replication"],
        },
    )
    assert resp.status_code == 201
    return resp.json()


# ---------------------------------------------------------------------------
# Register Agent
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_register_agent(client: AsyncClient, account: Account):
    data = await _register_agent(client, account)
    assert data["status"] == "registering"
    assert data["region"] == "us-south"
    assert data["account_id"] == str(account.id)
    assert "id" in data
    assert data["last_heartbeat"] is None


# ---------------------------------------------------------------------------
# Heartbeat
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_heartbeat_transitions_to_active(
    client: AsyncClient, account: Account
):
    agent_data = await _register_agent(client, account)
    agent_id = agent_data["id"]
    assert agent_data["status"] == "registering"

    resp = await client.post(f"/api/v1/agents/{agent_id}/heartbeat")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "active"
    assert data["last_heartbeat"] is not None


@pytest.mark.asyncio
async def test_heartbeat_not_found(client: AsyncClient):
    fake_id = str(uuid.uuid4())
    resp = await client.post(f"/api/v1/agents/{fake_id}/heartbeat")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# List Agents
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_agents(client: AsyncClient, account: Account):
    await _register_agent(client, account)
    await _register_agent(client, account)

    resp = await client.get("/api/v1/agents")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 2


@pytest.mark.asyncio
async def test_list_agents_filter_by_account(
    client: AsyncClient, account: Account
):
    await _register_agent(client, account)

    resp = await client.get(
        "/api/v1/agents",
        params={"account_id": str(account.id)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 1
    assert all(a["account_id"] == str(account.id) for a in data)


# ---------------------------------------------------------------------------
# Get Agent
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_agent(client: AsyncClient, account: Account):
    agent_data = await _register_agent(client, account)
    agent_id = agent_data["id"]

    resp = await client.get(f"/api/v1/agents/{agent_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == agent_id


@pytest.mark.asyncio
async def test_get_agent_not_found(client: AsyncClient):
    fake_id = str(uuid.uuid4())
    resp = await client.get(f"/api/v1/agents/{fake_id}")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Dispatch Command
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dispatch_command_to_active_agent(
    client: AsyncClient, account: Account
):
    agent_data = await _register_agent(client, account)
    agent_id = agent_data["id"]

    # Activate via heartbeat
    await client.post(f"/api/v1/agents/{agent_id}/heartbeat")

    resp = await client.post(
        f"/api/v1/agents/{agent_id}/command",
        json={
            "command": "take_snapshot",
            "params": {"volume_id": "vol-123"},
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["command"] == "take_snapshot"
    assert data["status"] == "dispatched"
    assert data["agent_id"] == agent_id


@pytest.mark.asyncio
async def test_dispatch_command_to_inactive_agent(
    client: AsyncClient, account: Account
):
    agent_data = await _register_agent(client, account)
    agent_id = agent_data["id"]
    # Agent is still in "registering" status (no heartbeat sent)

    resp = await client.post(
        f"/api/v1/agents/{agent_id}/command",
        json={
            "command": "take_snapshot",
            "params": {},
        },
    )
    assert resp.status_code == 400
    assert "not active" in resp.json()["detail"].lower()


# ---------------------------------------------------------------------------
# Decommission Agent
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_decommission_agent(client: AsyncClient, account: Account):
    agent_data = await _register_agent(client, account)
    agent_id = agent_data["id"]

    resp = await client.post(f"/api/v1/agents/{agent_id}/decommission")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "decommissioned"
    assert data["id"] == agent_id


@pytest.mark.asyncio
async def test_decommission_agent_not_found(client: AsyncClient):
    fake_id = str(uuid.uuid4())
    resp = await client.post(f"/api/v1/agents/{fake_id}/decommission")
    assert resp.status_code == 404
