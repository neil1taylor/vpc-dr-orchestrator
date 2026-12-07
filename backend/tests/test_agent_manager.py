"""Tests for the AgentManager service — registration, heartbeat, dispatch, and health."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.dr_agent import DRAgent
from app.services.agent_manager import OFFLINE_THRESHOLD_SECONDS, AgentManager


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Test Agent Account",
        ibm_cloud_account_id=f"test-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="enc",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
def agent_mgr() -> AgentManager:
    return AgentManager()


# -- register_agent -----------------------------------------------------------


@pytest.mark.asyncio
async def test_register_agent_creates_with_registering_status(
    db_session: AsyncSession, account: Account, agent_mgr: AgentManager
):
    agent = await agent_mgr.register_agent(
        vsi_id="vsi-001",
        region="us-south",
        account_id=account.id,
        capabilities=["snapshot", "replication"],
        db=db_session,
    )
    assert agent.status == "registering"
    assert agent.vsi_id == "vsi-001"
    assert agent.region == "us-south"
    assert agent.account_id == account.id
    assert agent.id is not None


# -- process_heartbeat --------------------------------------------------------


@pytest.mark.asyncio
async def test_process_heartbeat_updates_last_heartbeat_and_activates(
    db_session: AsyncSession, account: Account, agent_mgr: AgentManager
):
    agent = await agent_mgr.register_agent(
        vsi_id="vsi-002",
        region="us-south",
        account_id=account.id,
        capabilities=[],
        db=db_session,
    )
    assert agent.status == "registering"

    updated = await agent_mgr.process_heartbeat(agent.id, db_session)
    assert updated is not None
    assert updated.status == "active"
    assert updated.last_heartbeat is not None


@pytest.mark.asyncio
async def test_process_heartbeat_returns_none_for_nonexistent_agent(
    db_session: AsyncSession, agent_mgr: AgentManager
):
    result = await agent_mgr.process_heartbeat(uuid.uuid4(), db_session)
    assert result is None


@pytest.mark.asyncio
async def test_process_heartbeat_keeps_active_status(
    db_session: AsyncSession, account: Account, agent_mgr: AgentManager
):
    agent = await agent_mgr.register_agent(
        vsi_id="vsi-003",
        region="eu-de",
        account_id=account.id,
        capabilities=[],
        db=db_session,
    )
    # First heartbeat activates
    await agent_mgr.process_heartbeat(agent.id, db_session)
    # Second heartbeat keeps active
    updated = await agent_mgr.process_heartbeat(agent.id, db_session)
    assert updated.status == "active"


# -- get_agent ----------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_agent_returns_agent(
    db_session: AsyncSession, account: Account, agent_mgr: AgentManager
):
    agent = await agent_mgr.register_agent(
        vsi_id="vsi-004",
        region="us-east",
        account_id=account.id,
        capabilities=["snapshot"],
        db=db_session,
    )
    fetched = await agent_mgr.get_agent(agent.id, db_session)
    assert fetched is not None
    assert fetched.id == agent.id


@pytest.mark.asyncio
async def test_get_agent_returns_none_for_nonexistent(
    db_session: AsyncSession, agent_mgr: AgentManager
):
    result = await agent_mgr.get_agent(uuid.uuid4(), db_session)
    assert result is None


# -- list_agents --------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_agents_returns_all(
    db_session: AsyncSession, account: Account, agent_mgr: AgentManager
):
    await agent_mgr.register_agent(
        vsi_id="vsi-a",
        region="us-south",
        account_id=account.id,
        capabilities=[],
        db=db_session,
    )
    await agent_mgr.register_agent(
        vsi_id="vsi-b",
        region="us-east",
        account_id=account.id,
        capabilities=[],
        db=db_session,
    )
    agents = await agent_mgr.list_agents(account_id=None, db=db_session)
    assert len(agents) == 2


@pytest.mark.asyncio
async def test_list_agents_filters_by_account(db_session: AsyncSession, agent_mgr: AgentManager):
    acct1 = Account(
        name="Acct1",
        ibm_cloud_account_id=f"a1-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="enc",
    )
    acct2 = Account(
        name="Acct2",
        ibm_cloud_account_id=f"a2-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="enc",
    )
    db_session.add_all([acct1, acct2])
    await db_session.flush()

    await agent_mgr.register_agent(
        vsi_id="vsi-x",
        region="us-south",
        account_id=acct1.id,
        capabilities=[],
        db=db_session,
    )
    await agent_mgr.register_agent(
        vsi_id="vsi-y",
        region="us-south",
        account_id=acct2.id,
        capabilities=[],
        db=db_session,
    )

    result = await agent_mgr.list_agents(account_id=acct1.id, db=db_session)
    assert len(result) == 1
    assert result[0].vsi_id == "vsi-x"


# -- check_agent_health -------------------------------------------------------


@pytest.mark.asyncio
async def test_check_agent_health_marks_stale_agents_offline(
    db_session: AsyncSession, account: Account, agent_mgr: AgentManager
):
    agent = DRAgent(
        vsi_id="vsi-stale",
        region="us-south",
        status="active",
        last_heartbeat=datetime.now(UTC) - timedelta(seconds=OFFLINE_THRESHOLD_SECONDS + 30),
        capabilities_json="[]",
        account_id=account.id,
    )
    db_session.add(agent)
    await db_session.commit()

    offline_agents = await agent_mgr.check_agent_health(db_session)
    assert len(offline_agents) >= 1
    assert any(a.id == agent.id for a in offline_agents)

    refreshed = await agent_mgr.get_agent(agent.id, db_session)
    assert refreshed.status == "offline"


# -- dispatch_command ---------------------------------------------------------


@pytest.mark.asyncio
async def test_dispatch_command_returns_dispatched_for_active(
    db_session: AsyncSession, account: Account, agent_mgr: AgentManager
):
    agent = await agent_mgr.register_agent(
        vsi_id="vsi-active",
        region="us-south",
        account_id=account.id,
        capabilities=["snapshot"],
        db=db_session,
    )
    await agent_mgr.process_heartbeat(agent.id, db_session)  # activate

    result = await agent_mgr.dispatch_command(
        agent_id=agent.id,
        command="take_snapshot",
        params={"volume_id": "vol-001"},
        db=db_session,
    )
    assert result["status"] == "dispatched"
    assert result["command"] == "take_snapshot"


@pytest.mark.asyncio
async def test_dispatch_command_raises_for_inactive_agent(
    db_session: AsyncSession, account: Account, agent_mgr: AgentManager
):
    agent = await agent_mgr.register_agent(
        vsi_id="vsi-reg",
        region="us-south",
        account_id=account.id,
        capabilities=[],
        db=db_session,
    )
    # Agent is still "registering", not active
    with pytest.raises(ValueError, match="not active"):
        await agent_mgr.dispatch_command(
            agent_id=agent.id,
            command="test",
            params={},
            db=db_session,
        )


@pytest.mark.asyncio
async def test_dispatch_command_raises_for_nonexistent_agent(
    db_session: AsyncSession, agent_mgr: AgentManager
):
    with pytest.raises(ValueError, match="not found"):
        await agent_mgr.dispatch_command(
            agent_id=uuid.uuid4(),
            command="test",
            params={},
            db=db_session,
        )


# -- decommission_agent -------------------------------------------------------


@pytest.mark.asyncio
async def test_decommission_agent_sets_status(
    db_session: AsyncSession, account: Account, agent_mgr: AgentManager
):
    agent = await agent_mgr.register_agent(
        vsi_id="vsi-decom",
        region="us-south",
        account_id=account.id,
        capabilities=[],
        db=db_session,
    )
    result = await agent_mgr.decommission_agent(agent.id, db_session)
    assert result is not None
    assert result.status == "decommissioned"
