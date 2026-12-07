"""Full end-to-end workflow integration test.

Exercises the complete Phase 1 MVP flow using the mock provider:
  account -> application -> discovery -> assign resources -> schedule ->
  snapshot -> cross-region copy -> recovery -> confidence score updated
"""

import asyncio
import json
import uuid
from unittest.mock import patch

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application
from app.models.recovery import RecoveryEvent
from app.models.replication_schedule import ReplicationSchedule
from app.models.resource import Resource
from app.models.snapshot import Snapshot
from app.services.confidence_service import confidence_service
from app.services.failover import failover_controller
from app.services.replication import ReplicationManager
from app.services.retention import RetentionPolicyService
from app.services.topology import TopologyCloner

pytestmark = pytest.mark.asyncio


# ---- Fixtures ----


@pytest.fixture
async def test_account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Workflow Test Account",
        ibm_cloud_account_id=f"wf-{uuid.uuid4().hex[:8]}",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def test_app(db_session: AsyncSession, test_account: Account) -> Application:
    app = Application(
        name="Workflow Test App",
        description="End-to-end workflow test application",
        tier="essential",
        status="active",
        source_region="us-south",
        target_region="us-east",
        account_id=test_account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


# ---- Tests ----


async def test_discovery_finds_resources(client, test_account, db_session):
    """Step 1: Discovery scan finds VPC resources and persists them."""
    from tests.conftest import async_session_test

    with patch("app.services.discovery.async_session_factory", async_session_test):
        resp = await client.post(
            "/api/v1/discovery/scan",
            json={
                "account_id": str(test_account.id),
                "region": "us-south",
            },
        )
    assert resp.status_code == 200
    scan_id = resp.json()["scan_id"]

    # Poll until complete
    for _ in range(20):
        status_resp = await client.get(f"/api/v1/discovery/scan/{scan_id}")
        if status_resp.json()["status"] == "completed":
            break
        await asyncio.sleep(0.1)

    data = status_resp.json()
    assert data["status"] == "completed"
    assert data["resources_found"] > 0


async def test_assign_resources_to_application(
    db_session: AsyncSession, test_app: Application, test_account: Account
):
    """Step 2: Assign discovered resources to an application."""
    # Create some test resources
    resource_types = [
        ("vsi", "web-server-01"),
        ("volume", "web-server-01-boot"),
        ("subnet", "prod-subnet-1"),
        ("security_group", "web-sg"),
        ("vpc", "prod-vpc"),
        ("network_acl", "prod-default-acl"),
    ]
    resources = []
    raw_template = {
        "id": "",
        "zone": {"name": "us-south-1"},
        "profile": {"name": "bx2-2x8"},
        "vpc": {"id": "mock-vpc-id"},
        "primary_network_interface": {
            "subnet": {"id": "mock-subnet-id"},
        },
        "boot_volume_attachment": {
            "volume": {"id": "mock-provider-id-web-server-01-boot"},
        },
    }
    for rtype, name in resource_types:
        raw = {**raw_template, "id": f"mock-provider-id-{name}"}
        r = Resource(
            crn=f"crn:test:workflow:{uuid.uuid4().hex[:8]}",
            name=name,
            resource_type=rtype,
            region="us-south",
            vpc_id="mock-vpc-id",
            status="available",
            account_id=test_account.id,
            raw_data=json.dumps(raw),
        )
        db_session.add(r)
        resources.append(r)

    await db_session.flush()

    # Assign resources to the app
    for r in resources:
        r.application_id = test_app.id

    await db_session.commit()

    # Verify assignment
    result = await db_session.execute(
        select(Resource).where(Resource.application_id == test_app.id)
    )
    assigned = result.scalars().all()
    assert len(assigned) == len(resource_types)


async def test_create_replication_schedule(db_session: AsyncSession, test_app: Application):
    """Step 3: Create a replication schedule."""
    mgr = ReplicationManager()
    schedule = await mgr.create_schedule(test_app.id, db_session)

    assert schedule.status == "active"
    assert schedule.rpo_target_hours == 24.0  # essential tier
    assert schedule.target_region == "us-east"
    assert schedule.next_snapshot_at is not None


async def test_take_snapshot(
    db_session: AsyncSession, test_app: Application, test_account: Account
):
    """Step 4: Take snapshots of application volumes."""
    # Create volume resources
    vol = Resource(
        crn=f"crn:test:snap-vol:{uuid.uuid4().hex[:8]}",
        name="snap-test-vol",
        resource_type="volume",
        region="us-south",
        vpc_id="mock-vpc",
        status="available",
        account_id=test_account.id,
        application_id=test_app.id,
        raw_data='{"id": "mock-ibm-volume-001", "zone": {"name": "us-south-1"}}',
    )
    db_session.add(vol)
    await db_session.flush()

    # Create schedule first
    mgr = ReplicationManager()
    await mgr.create_schedule(test_app.id, db_session)

    # Take snapshot
    snapshots = await mgr.take_snapshot(test_app.id, db_session)
    assert len(snapshots) == 1
    assert snapshots[0].status == "available"
    assert snapshots[0].resource_id == vol.id
    assert "crn" in snapshots[0].snapshot_crn.lower() or snapshots[0].snapshot_crn != ""

    # Verify schedule was updated
    sched_result = await db_session.execute(
        select(ReplicationSchedule).where(ReplicationSchedule.application_id == test_app.id)
    )
    schedule = sched_result.scalar_one()
    assert schedule.last_snapshot_at is not None


async def test_copy_snapshots_cross_region(
    db_session: AsyncSession, test_app: Application, test_account: Account
):
    """Step 5: Copy snapshots cross-region."""
    # Setup: volume + snapshot
    vol = Resource(
        crn=f"crn:test:copy-vol:{uuid.uuid4().hex[:8]}",
        name="copy-test-vol",
        resource_type="volume",
        region="us-south",
        vpc_id="mock-vpc",
        status="available",
        account_id=test_account.id,
        application_id=test_app.id,
        raw_data='{"id": "mock-ibm-volume-002", "zone": {"name": "us-south-1"}}',
    )
    db_session.add(vol)
    await db_session.flush()

    mgr = ReplicationManager()
    await mgr.create_schedule(test_app.id, db_session)
    snapshots = await mgr.take_snapshot(test_app.id, db_session)
    assert len(snapshots) > 0

    # Copy cross-region
    copies = await mgr.copy_snapshots_cross_region(test_app.id, db_session)
    assert len(copies) > 0
    assert copies[0].region == "us-east"
    assert copies[0].copied_to_region == "us-east"


async def test_topology_cloning(
    db_session: AsyncSession, test_app: Application, test_account: Account
):
    """Step 6: Generate Terraform for topology cloning."""
    # Create VPC, subnet, SG, and ACL resources
    topo_resources = [
        (
            "vpc",
            "prod-vpc",
            {
                "id": "vpc-001",
                "name": "prod-vpc",
            },
        ),
        (
            "subnet",
            "prod-subnet",
            {
                "id": "sub-001",
                "name": "prod-subnet",
                "vpc": {"id": "vpc-001"},
                "zone": {"name": "us-south-1"},
                "ipv4_cidr_block": "10.240.0.0/24",
            },
        ),
        (
            "security_group",
            "web-sg",
            {
                "id": "sg-001",
                "name": "web-sg",
                "vpc": {"id": "vpc-001"},
                "rules": [
                    {"direction": "inbound", "protocol": "tcp", "port_min": 443, "port_max": 443}
                ],
            },
        ),
        (
            "network_acl",
            "default-acl",
            {
                "id": "acl-001",
                "name": "default-acl",
                "vpc": {"id": "vpc-001"},
                "rules": [
                    {
                        "name": "allow-all",
                        "action": "allow",
                        "direction": "inbound",
                        "source": "0.0.0.0/0",
                        "destination": "0.0.0.0/0",
                        "protocol": "all",
                    }
                ],
            },
        ),
    ]
    for rtype, name, raw_extra in topo_resources:
        r = Resource(
            crn=f"crn:test:topo:{uuid.uuid4().hex[:8]}",
            name=name,
            resource_type=rtype,
            region="us-south",
            vpc_id="vpc-001",
            status="available",
            account_id=test_account.id,
            application_id=test_app.id,
            raw_data=json.dumps(raw_extra),
        )
        db_session.add(r)
    await db_session.flush()

    cloner = TopologyCloner()
    result = await cloner.clone_topology(test_app.id, "us-east", db_session)

    assert result["status"] == "generated"
    assert result["resources_cloned"]["vpcs"] >= 1
    assert result["resources_cloned"]["subnets"] >= 1
    assert result["resources_cloned"]["security_groups"] >= 1
    assert result["resources_cloned"]["network_acls"] >= 1
    assert "ibm_is_vpc" in result["terraform_hcl"]
    assert "ibm_is_subnet" in result["terraform_hcl"]
    assert "ibm_is_security_group" in result["terraform_hcl"]
    assert "ibm_is_network_acl" in result["terraform_hcl"]


async def test_recovery_workflow(
    db_session: AsyncSession, test_app: Application, test_account: Account
):
    """Step 7: Initiate recovery and verify all steps execute to completion."""
    # Setup: Create resources + snapshots
    vol = Resource(
        crn=f"crn:test:rec-vol:{uuid.uuid4().hex[:8]}",
        name="rec-test-vol",
        resource_type="volume",
        region="us-south",
        vpc_id="mock-vpc",
        status="available",
        account_id=test_account.id,
        application_id=test_app.id,
        raw_data='{"id": "mock-ibm-rec-vol", "zone": {"name": "us-south-1"}}',
    )
    vsi_raw = {
        "id": "mock-ibm-rec-vsi",
        "zone": {"name": "us-south-1"},
        "profile": {"name": "bx2-2x8"},
        "vpc": {"id": "mock-vpc"},
        "primary_network_interface": {"subnet": {"id": "mock-subnet"}},
        "boot_volume_attachment": {
            "volume": {"id": "mock-ibm-rec-vol"},
        },
    }
    vsi = Resource(
        crn=f"crn:test:rec-vsi:{uuid.uuid4().hex[:8]}",
        name="rec-test-server",
        resource_type="vsi",
        region="us-south",
        vpc_id="mock-vpc",
        status="available",
        account_id=test_account.id,
        application_id=test_app.id,
        raw_data=json.dumps(vsi_raw),
    )
    db_session.add_all([vol, vsi])
    await db_session.flush()

    # Create snapshot so recovery validation passes — use the same session factory
    # that the failover controller will use
    from tests.conftest import async_session_test

    async with async_session_test() as snap_session:
        # Re-create the resources in this session's view
        snap_session.add(
            Snapshot(
                resource_id=vol.id,
                snapshot_crn=f"crn:v1:bluemix:public:is:us-south:a/mock::snapshot:{uuid.uuid4()}",
                status="available",
                region="us-south",
                size_gb=100,
            )
        )
        await snap_session.commit()

    # Also commit in the test session so both see it
    await db_session.commit()

    # Initiate recovery
    failover_controller.set_session_factory(async_session_test)

    event = await failover_controller.initiate_failover(
        application_id=test_app.id,
        event_type="failover",
        target_region="us-east",
        initiated_by=None,
        db=db_session,
    )

    assert event.status == "running"

    # Wait for recovery to complete — use the shared session factory
    for _ in range(60):
        async with async_session_test() as check_session:
            result = await check_session.execute(
                select(RecoveryEvent).where(RecoveryEvent.id == event.id)
            )
            refreshed = result.scalar_one()
            if refreshed.status in ("completed", "failed"):
                break
        await asyncio.sleep(0.2)

    # Re-read final status
    async with async_session_test() as final_session:
        result = await final_session.execute(
            select(RecoveryEvent).where(RecoveryEvent.id == event.id)
        )
        final_event = result.scalar_one()
    assert final_event.status == "completed", f"Recovery failed: {final_event.error_message}"
    assert final_event.progress_pct == 100


async def test_confidence_score_calculation(
    db_session: AsyncSession, test_app: Application, test_account: Account
):
    """Step 8: Verify confidence score reflects protection state."""
    # Unprotected app — no resources, no schedule
    score = await confidence_service.calculate_readiness(test_app.id, db_session)
    assert score < 50  # Low confidence without resources/snapshots

    # Add resource + schedule + snapshot
    vol = Resource(
        crn=f"crn:test:conf-vol:{uuid.uuid4().hex[:8]}",
        name="conf-test-vol",
        resource_type="volume",
        region="us-south",
        vpc_id="mock-vpc",
        status="available",
        account_id=test_account.id,
        application_id=test_app.id,
        raw_data='{"id": "mock-ibm-conf-vol"}',
    )
    db_session.add(vol)
    await db_session.flush()

    mgr = ReplicationManager()
    await mgr.create_schedule(test_app.id, db_session)
    await mgr.take_snapshot(test_app.id, db_session)

    # Recalculate
    score_after = await confidence_service.calculate_readiness(test_app.id, db_session)
    assert score_after > score  # Score should improve with protection


async def test_retention_marks_expired(
    db_session: AsyncSession, test_app: Application, test_account: Account
):
    """Step 9: Retention policy marks old snapshots as expired."""
    from datetime import UTC, datetime, timedelta

    vol = Resource(
        crn=f"crn:test:ret-vol:{uuid.uuid4().hex[:8]}",
        name="ret-test-vol",
        resource_type="volume",
        region="us-south",
        vpc_id="mock-vpc",
        status="available",
        account_id=test_account.id,
        application_id=test_app.id,
        raw_data='{"id": "mock-ibm-ret-vol"}',
    )
    db_session.add(vol)
    await db_session.flush()

    # Create an old snapshot (older than essential tier's 7-day retention)
    old_snapshot = Snapshot(
        resource_id=vol.id,
        snapshot_crn=f"crn:test:old-snap:{uuid.uuid4().hex[:8]}",
        status="available",
        region="us-south",
        size_gb=100,
        captured_at=datetime.now(UTC) - timedelta(days=10),
    )
    db_session.add(old_snapshot)
    await db_session.flush()

    retention = RetentionPolicyService()
    result = await retention.apply_retention(test_app.id, db_session)

    assert result["total_checked"] == 1
    assert result["marked_expired"] == 1

    await db_session.refresh(old_snapshot)
    assert old_snapshot.status == "expired"
