"""Tests for the StandbyManagerService — provision, sync, activate, decommission."""

import json
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application
from app.models.resource import Resource
from app.models.snapshot import Snapshot
from app.services.standby_manager import StandbyManagerService


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Standby Account",
        ibm_cloud_account_id=f"test-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="enc",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def critical_app(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="CriticalApp",
        tier="critical",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.fixture
async def essential_app(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="EssentialApp",
        tier="essential",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.fixture
async def vsi_resource(
    db_session: AsyncSession, account: Account, critical_app: Application
) -> Resource:
    res = Resource(
        crn=f"crn:v1:vsi:{uuid.uuid4()}",
        name="test-vsi-standby",
        resource_type="vsi",
        region="us-south",
        vpc_id="vpc-001",
        status="running",
        application_id=critical_app.id,
        account_id=account.id,
        raw_data=json.dumps(
            {
                "profile": {"name": "bx2-4x16"},
                "image": {"id": "image-123"},
                "zone": {"name": "us-south-1"},
                "primary_network_interface": {"subnet": {"id": "subnet-abc"}},
            }
        ),
    )
    db_session.add(res)
    await db_session.flush()
    return res


@pytest.fixture
async def snapshot_for_vsi(db_session: AsyncSession, vsi_resource: Resource) -> Snapshot:
    snap = Snapshot(
        resource_id=vsi_resource.id,
        snapshot_crn=f"crn:snap:vsi-{uuid.uuid4()}",
        status="available",
        region="us-south",
        size_gb=50,
        captured_at=datetime.now(UTC),
    )
    db_session.add(snap)
    await db_session.flush()
    return snap


@pytest.fixture
def standby_svc() -> StandbyManagerService:
    return StandbyManagerService()


# -- provision_standby --------------------------------------------------------


@pytest.mark.asyncio
async def test_provision_standby_creates_standby_resources(
    db_session: AsyncSession,
    critical_app: Application,
    vsi_resource: Resource,
    snapshot_for_vsi: Snapshot,
    standby_svc: StandbyManagerService,
):
    standbys = await standby_svc.provision_standby(critical_app.id, db_session)
    assert len(standbys) == 1
    s = standbys[0]
    assert s.application_id == critical_app.id
    assert s.source_resource_id == vsi_resource.id
    assert s.target_region == "us-east"
    assert s.status == "ready"
    assert s.target_vsi_id is not None


@pytest.mark.asyncio
async def test_provision_standby_raises_for_non_standby_tier(
    db_session: AsyncSession,
    essential_app: Application,
    standby_svc: StandbyManagerService,
):
    with pytest.raises(ValueError, match="tier"):
        await standby_svc.provision_standby(essential_app.id, db_session)


@pytest.mark.asyncio
async def test_provision_standby_raises_for_no_vsi_resources(
    db_session: AsyncSession,
    account: Account,
    standby_svc: StandbyManagerService,
):
    # Create a critical app with no VSI resources
    app = Application(
        name="EmptyCriticalApp",
        tier="critical",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()

    with pytest.raises(ValueError, match="no VSI resources"):
        await standby_svc.provision_standby(app.id, db_session)


@pytest.mark.asyncio
async def test_provision_standby_skips_existing_standby(
    db_session: AsyncSession,
    critical_app: Application,
    vsi_resource: Resource,
    snapshot_for_vsi: Snapshot,
    standby_svc: StandbyManagerService,
):
    # First provision
    first = await standby_svc.provision_standby(critical_app.id, db_session)
    assert len(first) == 1

    # Second provision should skip since standby already exists
    second = await standby_svc.provision_standby(critical_app.id, db_session)
    assert len(second) == 0


@pytest.mark.asyncio
async def test_provision_standby_raises_for_nonexistent_app(
    db_session: AsyncSession,
    standby_svc: StandbyManagerService,
):
    with pytest.raises(ValueError, match="not found"):
        await standby_svc.provision_standby(uuid.uuid4(), db_session)


# -- sync_standby -------------------------------------------------------------


@pytest.mark.asyncio
async def test_sync_standby_updates_sync_status(
    db_session: AsyncSession,
    critical_app: Application,
    vsi_resource: Resource,
    snapshot_for_vsi: Snapshot,
    standby_svc: StandbyManagerService,
):
    await standby_svc.provision_standby(critical_app.id, db_session)

    synced = await standby_svc.sync_standby(critical_app.id, db_session)
    assert len(synced) >= 1
    for s in synced:
        assert s.sync_status == "synced"
        assert s.last_synced_at is not None


@pytest.mark.asyncio
async def test_sync_standby_returns_empty_when_none_ready(
    db_session: AsyncSession,
    critical_app: Application,
    standby_svc: StandbyManagerService,
):
    # No standby resources provisioned
    synced = await standby_svc.sync_standby(critical_app.id, db_session)
    assert len(synced) == 0


# -- activate_standby ---------------------------------------------------------


@pytest.mark.asyncio
async def test_activate_standby_transitions_to_active(
    db_session: AsyncSession,
    critical_app: Application,
    vsi_resource: Resource,
    snapshot_for_vsi: Snapshot,
    standby_svc: StandbyManagerService,
):
    await standby_svc.provision_standby(critical_app.id, db_session)

    activated = await standby_svc.activate_standby(critical_app.id, db_session)
    assert len(activated) >= 1
    for s in activated:
        assert s.status == "active"


@pytest.mark.asyncio
async def test_activate_standby_raises_when_none_ready(
    db_session: AsyncSession,
    critical_app: Application,
    standby_svc: StandbyManagerService,
):
    with pytest.raises(ValueError, match="No ready standby"):
        await standby_svc.activate_standby(critical_app.id, db_session)


# -- decommission_standby -----------------------------------------------------


@pytest.mark.asyncio
async def test_decommission_standby_sets_decommissioned_status(
    db_session: AsyncSession,
    critical_app: Application,
    vsi_resource: Resource,
    snapshot_for_vsi: Snapshot,
    standby_svc: StandbyManagerService,
):
    await standby_svc.provision_standby(critical_app.id, db_session)

    decommissioned = await standby_svc.decommission_standby(critical_app.id, db_session)
    assert len(decommissioned) >= 1
    for s in decommissioned:
        assert s.status == "decommissioned"
        assert s.target_vsi_id is None


@pytest.mark.asyncio
async def test_decommission_standby_returns_empty_when_already_decommissioned(
    db_session: AsyncSession,
    critical_app: Application,
    vsi_resource: Resource,
    snapshot_for_vsi: Snapshot,
    standby_svc: StandbyManagerService,
):
    await standby_svc.provision_standby(critical_app.id, db_session)
    await standby_svc.decommission_standby(critical_app.id, db_session)

    # Second decommission should find nothing non-decommissioned
    result = await standby_svc.decommission_standby(critical_app.id, db_session)
    assert len(result) == 0


# -- get_standby_status -------------------------------------------------------


@pytest.mark.asyncio
async def test_get_standby_status_returns_overall_status(
    db_session: AsyncSession,
    critical_app: Application,
    vsi_resource: Resource,
    snapshot_for_vsi: Snapshot,
    standby_svc: StandbyManagerService,
):
    await standby_svc.provision_standby(critical_app.id, db_session)

    status = await standby_svc.get_standby_status(critical_app.id, db_session)
    assert status["application_id"] == str(critical_app.id)
    assert status["application_name"] == "CriticalApp"
    assert status["tier"] == "critical"
    assert status["target_region"] == "us-east"
    assert status["overall_status"] == "ready"
    assert status["total_standby"] == 1
    assert len(status["resources"]) == 1


@pytest.mark.asyncio
async def test_get_standby_status_none_when_no_standbys(
    db_session: AsyncSession,
    critical_app: Application,
    standby_svc: StandbyManagerService,
):
    status = await standby_svc.get_standby_status(critical_app.id, db_session)
    assert status["overall_status"] == "none"
    assert status["total_standby"] == 0
