"""Tests for the DriftDetectorService — topology capture, comparison, drift checking."""

import json
import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application
from app.models.resource import Resource
from app.models.topology_snapshot import TopologySnapshot
from app.services.drift_detector import (
    CATEGORY_SG_RULE_CHANGE,
    SEVERITY_CRITICAL,
    SEVERITY_INFO,
    DriftDetectorService,
)


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Drift Account",
        ibm_cloud_account_id=f"test-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="enc",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def application(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="DriftApp",
        tier="business",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.fixture
def drift_svc() -> DriftDetectorService:
    return DriftDetectorService()


# -- capture_topology ---------------------------------------------------------


@pytest.mark.asyncio
async def test_capture_topology_returns_categorised_resources(
    db_session: AsyncSession,
    application: Application,
    account: Account,
    drift_svc: DriftDetectorService,
):
    # Create various resource types
    resources = [
        Resource(
            crn=f"crn:vpc:{uuid.uuid4()}",
            name="my-vpc",
            resource_type="vpc",
            region="us-south",
            vpc_id="vpc-001",
            status="available",
            application_id=application.id,
            account_id=account.id,
            raw_data="{}",
        ),
        Resource(
            crn=f"crn:subnet:{uuid.uuid4()}",
            name="my-subnet",
            resource_type="subnet",
            region="us-south",
            vpc_id="vpc-001",
            status="available",
            application_id=application.id,
            account_id=account.id,
            raw_data="{}",
        ),
        Resource(
            crn=f"crn:vsi:{uuid.uuid4()}",
            name="my-vsi",
            resource_type="vsi",
            region="us-south",
            vpc_id="vpc-001",
            status="running",
            application_id=application.id,
            account_id=account.id,
            raw_data="{}",
        ),
    ]
    db_session.add_all(resources)
    await db_session.flush()

    topology = await drift_svc.capture_topology(application.id, db_session)
    assert len(topology["vpcs"]) == 1
    assert len(topology["subnets"]) == 1
    assert len(topology["instances"]) == 1
    assert topology["metadata"]["application_name"] == "DriftApp"
    assert topology["metadata"]["total_resources"] == 3


@pytest.mark.asyncio
async def test_capture_topology_raises_for_nonexistent_app(
    db_session: AsyncSession,
    drift_svc: DriftDetectorService,
):
    with pytest.raises(ValueError, match="not found"):
        await drift_svc.capture_topology(uuid.uuid4(), db_session)


@pytest.mark.asyncio
async def test_capture_topology_empty_resources(
    db_session: AsyncSession,
    application: Application,
    drift_svc: DriftDetectorService,
):
    topology = await drift_svc.capture_topology(application.id, db_session)
    assert topology["metadata"]["total_resources"] == 0
    assert topology["vpcs"] == []
    assert topology["subnets"] == []


# -- compare_topologies -------------------------------------------------------


def test_compare_topologies_detects_removed_resources(
    drift_svc: DriftDetectorService,
):
    source = {
        "vpcs": [
            {"name": "vpc-a", "status": "available", "raw": {}},
            {"name": "vpc-b", "status": "available", "raw": {}},
        ],
        "subnets": [],
        "security_groups": [],
        "instances": [],
        "acls": [],
    }
    target = {
        "vpcs": [
            {"name": "vpc-a", "status": "available", "raw": {}},
        ],
        "subnets": [],
        "security_groups": [],
        "instances": [],
        "acls": [],
    }
    drifts = drift_svc.compare_topologies(source, target)
    assert len(drifts) == 1
    assert drifts[0]["action"] == "removed"
    assert drifts[0]["resource_name"] == "vpc-b"
    assert drifts[0]["severity"] == SEVERITY_CRITICAL  # VPC change is critical


def test_compare_topologies_detects_added_resources(
    drift_svc: DriftDetectorService,
):
    source = {
        "vpcs": [],
        "subnets": [
            {"name": "subnet-a", "status": "available", "raw": {}},
        ],
        "security_groups": [],
        "instances": [],
        "acls": [],
    }
    target = {
        "vpcs": [],
        "subnets": [
            {"name": "subnet-a", "status": "available", "raw": {}},
            {"name": "subnet-extra", "status": "available", "raw": {}},
        ],
        "security_groups": [],
        "instances": [],
        "acls": [],
    }
    drifts = drift_svc.compare_topologies(source, target)
    assert len(drifts) == 1
    assert drifts[0]["action"] == "added"
    assert drifts[0]["severity"] == SEVERITY_INFO


def test_compare_topologies_detects_modified_status(
    drift_svc: DriftDetectorService,
):
    source = {
        "vpcs": [],
        "subnets": [],
        "security_groups": [],
        "instances": [
            {"name": "vsi-1", "status": "running", "raw": {}},
        ],
        "acls": [],
    }
    target = {
        "vpcs": [],
        "subnets": [],
        "security_groups": [],
        "instances": [
            {"name": "vsi-1", "status": "stopped", "raw": {}},
        ],
        "acls": [],
    }
    drifts = drift_svc.compare_topologies(source, target)
    assert len(drifts) == 1
    assert drifts[0]["action"] == "modified"
    assert "status changed" in drifts[0]["details"]


def test_compare_topologies_detects_sg_rule_count_change(
    drift_svc: DriftDetectorService,
):
    source = {
        "vpcs": [],
        "subnets": [],
        "security_groups": [
            {"name": "sg-1", "status": "active", "raw": {"rules": [1, 2, 3]}},
        ],
        "instances": [],
        "acls": [],
    }
    target = {
        "vpcs": [],
        "subnets": [],
        "security_groups": [
            {"name": "sg-1", "status": "active", "raw": {"rules": [1]}},
        ],
        "instances": [],
        "acls": [],
    }
    drifts = drift_svc.compare_topologies(source, target)
    assert len(drifts) == 1
    assert drifts[0]["category"] == CATEGORY_SG_RULE_CHANGE
    assert drifts[0]["severity"] == SEVERITY_CRITICAL


def test_compare_topologies_no_drift_on_identical(
    drift_svc: DriftDetectorService,
):
    topo = {
        "vpcs": [{"name": "vpc-1", "status": "available", "raw": {}}],
        "subnets": [{"name": "sub-1", "status": "available", "raw": {}}],
        "security_groups": [],
        "instances": [],
        "acls": [],
    }
    drifts = drift_svc.compare_topologies(topo, topo)
    assert len(drifts) == 0


# -- check_drift --------------------------------------------------------------


@pytest.mark.asyncio
async def test_check_drift_creates_drift_check_record(
    db_session: AsyncSession,
    application: Application,
    drift_svc: DriftDetectorService,
):
    drift_check = await drift_svc.check_drift(application.id, db_session)
    assert drift_check.application_id == application.id
    assert drift_check.status == "completed"
    assert drift_check.drifts_found == 0  # No prior target topology => baseline


@pytest.mark.asyncio
async def test_check_drift_detects_drifts_against_stored_snapshot(
    db_session: AsyncSession,
    application: Application,
    account: Account,
    drift_svc: DriftDetectorService,
):
    # Store a previous target topology with a VPC
    target_topo = {
        "vpcs": [{"name": "vpc-existing", "status": "available", "raw": {}}],
        "subnets": [],
        "security_groups": [],
        "instances": [],
        "acls": [],
    }
    snap = TopologySnapshot(
        application_id=application.id,
        source_topology=json.dumps({}),
        target_topology=json.dumps(target_topo),
        drift_status="clean",
        snapshot_type="manual",
    )
    db_session.add(snap)
    await db_session.flush()

    # Current source has no VPCs at all => vpc-existing is "added" in target
    drift_check = await drift_svc.check_drift(application.id, db_session)
    assert drift_check.status == "completed"
    # The target has vpc-existing but source has none => "added" drift
    assert drift_check.drifts_found >= 1


# -- get_drift_history --------------------------------------------------------


@pytest.mark.asyncio
async def test_get_drift_history_returns_recent_checks(
    db_session: AsyncSession,
    application: Application,
    drift_svc: DriftDetectorService,
):
    # Run two drift checks
    await drift_svc.check_drift(application.id, db_session)
    await drift_svc.check_drift(application.id, db_session)

    history = await drift_svc.get_drift_history(application.id, db_session)
    assert len(history) == 2
    # Most recent first
    assert history[0].created_at >= history[1].created_at


@pytest.mark.asyncio
async def test_get_drift_history_respects_limit(
    db_session: AsyncSession,
    application: Application,
    drift_svc: DriftDetectorService,
):
    for _ in range(5):
        await drift_svc.check_drift(application.id, db_session)

    history = await drift_svc.get_drift_history(application.id, db_session, limit=3)
    assert len(history) == 3


# -- save_topology_snapshot ---------------------------------------------------


@pytest.mark.asyncio
async def test_save_topology_snapshot_persists_data(
    db_session: AsyncSession,
    application: Application,
    drift_svc: DriftDetectorService,
):
    source = {"vpcs": [{"name": "vpc-1"}]}
    target = {"vpcs": [{"name": "vpc-1-dr"}]}

    snapshot = await drift_svc.save_topology_snapshot(
        app_id=application.id,
        source_topology=source,
        target_topology=target,
        terraform_hcl="resource {}",
        db=db_session,
    )
    assert snapshot.application_id == application.id
    assert snapshot.drift_status == "unknown"
    assert snapshot.snapshot_type == "manual"
    assert json.loads(snapshot.source_topology) == source
    assert json.loads(snapshot.target_topology) == target
    assert snapshot.terraform_hcl == "resource {}"


@pytest.mark.asyncio
async def test_save_topology_snapshot_without_target(
    db_session: AsyncSession,
    application: Application,
    drift_svc: DriftDetectorService,
):
    source = {"vpcs": []}
    snapshot = await drift_svc.save_topology_snapshot(
        app_id=application.id,
        source_topology=source,
        target_topology=None,
        terraform_hcl=None,
        db=db_session,
    )
    assert snapshot.target_topology is None
    assert snapshot.terraform_hcl is None
