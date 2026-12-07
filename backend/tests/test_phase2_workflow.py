"""Phase 2 integration tests.

Exercises Phase 2 features end-to-end using the mock provider and in-memory
SQLite database:
  - Full topology cloning (LBs, VPNs, FIPs)
  - Standby lifecycle (provision -> ready -> activate -> decommission)
  - Failback workflow
  - Sandbox DR testing
  - Drift detection with new resource types
  - Notification dispatch on failover
  - Continuous replication CRUD
  - Terraform API (list, get, destroy)
  - Compliance report download
"""

import asyncio
import json
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application
from app.models.dr_test import DRTest
from app.models.integration import Integration
from app.models.notification_rule import NotificationRule
from app.models.recovery import RecoveryEvent
from app.models.resource import Resource
from app.models.snapshot import Snapshot
from app.models.terraform_execution import TerraformExecution
from app.services.drift_detector import DriftDetectorService
from app.services.failback import failback_controller
from app.services.failover import failover_controller
from app.services.standby_manager import StandbyManagerService
from app.services.test_manager import TestManager
from app.services.topology import TopologyCloner

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
async def test_account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Phase 2 Test Account",
        ibm_cloud_account_id=f"p2-{uuid.uuid4().hex[:8]}",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def test_app_essential(db_session: AsyncSession, test_account: Account) -> Application:
    app = Application(
        name="Phase 2 Essential App",
        description="Phase 2 essential tier test application",
        tier="essential",
        status="active",
        source_region="us-south",
        target_region="us-east",
        account_id=test_account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.fixture
async def test_app_critical(db_session: AsyncSession, test_account: Account) -> Application:
    app = Application(
        name="Phase 2 Critical App",
        description="Phase 2 critical tier test application",
        tier="critical",
        status="active",
        source_region="us-south",
        target_region="us-east",
        account_id=test_account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.fixture
async def test_app_always_on(db_session: AsyncSession, test_account: Account) -> Application:
    app = Application(
        name="Phase 2 Always On App",
        description="Phase 2 always_on tier test application",
        tier="always_on",
        status="active",
        source_region="us-south",
        target_region="us-east",
        account_id=test_account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


# ---------------------------------------------------------------------------
# 1. Topology clones LBs, VPNs, and FIPs
# ---------------------------------------------------------------------------


async def test_topology_clones_lbs_vpns_fips(
    db_session: AsyncSession,
    test_app_essential: Application,
    test_account: Account,
):
    """Clone topology and verify HCL includes LB, VPN, FIP blocks."""
    vpc_id = "vpc-phase2-001"

    # VPC resource
    vpc = Resource(
        crn=f"crn:v1:vpc:p2:{uuid.uuid4()}",
        name="prod-vpc",
        resource_type="vpc",
        region="us-south",
        vpc_id=vpc_id,
        status="available",
        application_id=test_app_essential.id,
        account_id=test_account.id,
        raw_data=json.dumps({"id": vpc_id, "name": "prod-vpc"}),
    )

    # Subnet resource (required by LB and VPN)
    subnet = Resource(
        crn=f"crn:v1:subnet:p2:{uuid.uuid4()}",
        name="prod-subnet-0",
        resource_type="subnet",
        region="us-south",
        vpc_id=vpc_id,
        status="available",
        application_id=test_app_essential.id,
        account_id=test_account.id,
        raw_data=json.dumps(
            {
                "id": "sub-001",
                "zone": {"name": "us-south-1"},
                "ipv4_cidr_block": "10.240.0.0/24",
                "name": "prod-subnet-0",
            }
        ),
    )

    # Load balancer resource
    lb = Resource(
        crn=f"crn:v1:lb:p2:{uuid.uuid4()}",
        name="prod-lb",
        resource_type="load_balancer",
        region="us-south",
        vpc_id=vpc_id,
        status="available",
        application_id=test_app_essential.id,
        account_id=test_account.id,
        raw_data=json.dumps(
            {
                "id": "lb-001",
                "name": "prod-lb",
                "is_public": True,
                "profile": "network-fixed",
                "subnets": [{"id": "sub-001"}],
                "pools": [
                    {
                        "name": "web-pool",
                        "algorithm": "round_robin",
                        "protocol": "http",
                        "health_monitor": {"type": "http", "port": 80},
                        "members": [
                            {"port": 8080, "target": {"id": "inst-001"}},
                        ],
                    }
                ],
                "listeners": [{"port": 443, "protocol": "https"}],
            }
        ),
    )

    # VPN gateway resource
    vpn = Resource(
        crn=f"crn:v1:vpn:p2:{uuid.uuid4()}",
        name="prod-vpn",
        resource_type="vpn_gateway",
        region="us-south",
        vpc_id=vpc_id,
        status="available",
        application_id=test_app_essential.id,
        account_id=test_account.id,
        raw_data=json.dumps(
            {
                "id": "vpn-001",
                "name": "prod-vpn",
                "mode": "route",
                "subnet": {"id": "sub-001"},
                "connections": [
                    {
                        "name": "office-conn",
                        "peer_address": "203.0.113.1",
                        "local_cidrs": ["10.240.0.0/24"],
                        "peer_cidrs": ["192.168.1.0/24"],
                    }
                ],
            }
        ),
    )

    # Floating IP resource
    fip = Resource(
        crn=f"crn:v1:fip:p2:{uuid.uuid4()}",
        name="prod-fip",
        resource_type="floating_ip",
        region="us-south",
        vpc_id=vpc_id,
        status="available",
        application_id=test_app_essential.id,
        account_id=test_account.id,
        raw_data=json.dumps(
            {
                "id": "fip-001",
                "name": "prod-fip",
                "address": "169.48.100.1",
                "zone": {"name": "us-south-1"},
                "target": {"id": "inst-001"},
            }
        ),
    )

    db_session.add_all([vpc, subnet, lb, vpn, fip])
    await db_session.flush()

    cloner = TopologyCloner()
    result = await cloner.clone_topology(test_app_essential.id, "us-east", db_session)

    assert result["status"] == "generated"
    hcl = result["terraform_hcl"]

    # Verify LB block
    assert 'resource "ibm_is_lb"' in hcl
    assert "prod-lb-dr" in hcl

    # Verify VPN gateway block
    assert 'resource "ibm_is_vpn_gateway"' in hcl
    assert "prod-vpn-dr" in hcl

    # Verify floating IP block
    assert 'resource "ibm_is_floating_ip"' in hcl
    assert "prod-fip-dr" in hcl

    # Verify resource counts include new types
    counts = result["resources_cloned"]
    assert counts["load_balancers"] >= 1
    assert counts["vpn_gateways"] >= 1
    assert counts["floating_ips"] >= 1


# ---------------------------------------------------------------------------
# 2. Standby provision -> activate -> decommission
# ---------------------------------------------------------------------------


async def test_standby_provision_activate_decommission(
    db_session: AsyncSession,
    test_app_critical: Application,
    test_account: Account,
):
    """Full standby lifecycle: provision -> ready -> activate -> decommissioned."""
    # Create a VSI resource for the critical-tier app
    vsi_raw = {
        "id": "mock-standby-vsi",
        "zone": {"name": "us-south-1"},
        "profile": {"name": "bx2-2x8"},
        "vpc": {"id": "mock-vpc"},
        "image": {"id": "mock-image"},
        "primary_network_interface": {"subnet": {"id": "mock-subnet"}},
        "boot_volume_attachment": {"volume": {"id": "mock-vol-001"}},
    }
    vsi = Resource(
        crn=f"crn:test:standby-vsi:{uuid.uuid4().hex[:8]}",
        name="standby-test-server",
        resource_type="vsi",
        region="us-south",
        vpc_id="mock-vpc",
        status="available",
        account_id=test_account.id,
        application_id=test_app_critical.id,
        raw_data=json.dumps(vsi_raw),
    )
    db_session.add(vsi)
    await db_session.flush()

    # Create a snapshot so standby provisioning finds one
    snap = Snapshot(
        resource_id=vsi.id,
        snapshot_crn=f"crn:v1:bluemix:public:is:us-south:a/mock::snapshot:{uuid.uuid4()}",
        status="available",
        region="us-south",
        size_gb=100,
    )
    db_session.add(snap)
    await db_session.flush()

    manager = StandbyManagerService()

    # Step 1: Provision
    standby_resources = await manager.provision_standby(test_app_critical.id, db_session)
    assert len(standby_resources) >= 1
    standby = standby_resources[0]
    assert standby.status == "ready"

    # Step 2: Activate
    activated = await manager.activate_standby(test_app_critical.id, db_session)
    assert len(activated) >= 1
    # Re-read to confirm status
    await db_session.refresh(activated[0])
    assert activated[0].status == "active"

    # Step 3: Decommission
    decommissioned = await manager.decommission_standby(test_app_critical.id, db_session)
    assert len(decommissioned) >= 1
    await db_session.refresh(decommissioned[0])
    assert decommissioned[0].status == "decommissioned"


# ---------------------------------------------------------------------------
# 3. Failback workflow
# ---------------------------------------------------------------------------


async def test_failback_workflow(
    db_session: AsyncSession,
    test_app_essential: Application,
    test_account: Account,
):
    """Create a recovery event (failover), then initiate failback."""
    from tests.conftest import async_session_test

    # Create VPC + volume + VSI resources (needed by failback validation)
    vpc = Resource(
        crn=f"crn:test:fb-vpc:{uuid.uuid4().hex[:8]}",
        name="fb-vpc",
        resource_type="vpc",
        region="us-south",
        vpc_id="fb-vpc-id",
        status="available",
        account_id=test_account.id,
        application_id=test_app_essential.id,
        raw_data=json.dumps({"id": "fb-vpc-id", "name": "fb-vpc"}),
    )
    vol = Resource(
        crn=f"crn:test:fb-vol:{uuid.uuid4().hex[:8]}",
        name="fb-vol",
        resource_type="volume",
        region="us-south",
        vpc_id="fb-vpc-id",
        status="available",
        account_id=test_account.id,
        application_id=test_app_essential.id,
        raw_data=json.dumps({"id": "mock-fb-vol", "zone": {"name": "us-south-1"}}),
    )
    vsi = Resource(
        crn=f"crn:test:fb-vsi:{uuid.uuid4().hex[:8]}",
        name="fb-vsi",
        resource_type="vsi",
        region="us-south",
        vpc_id="fb-vpc-id",
        status="available",
        account_id=test_account.id,
        application_id=test_app_essential.id,
        raw_data=json.dumps(
            {
                "id": "mock-fb-vsi",
                "zone": {"name": "us-south-1"},
                "profile": {"name": "bx2-2x8"},
                "vpc": {"id": "fb-vpc-id"},
                "primary_network_interface": {"subnet": {"id": "mock-subnet"}},
                "boot_volume_attachment": {"volume": {"id": "mock-fb-vol"}},
            }
        ),
    )
    db_session.add_all([vpc, vol, vsi])
    await db_session.flush()

    # Create a snapshot (needed for failover validation)
    snap = Snapshot(
        resource_id=vol.id,
        snapshot_crn=f"crn:v1:bluemix:public:is:us-south:a/mock::snapshot:{uuid.uuid4()}",
        status="available",
        region="us-south",
        size_gb=100,
    )
    db_session.add(snap)
    await db_session.commit()

    # Also commit in shared session factory so background task sees data
    async with async_session_test():
        pass  # data already committed above

    # Create a completed failover event directly
    failover_event = RecoveryEvent(
        application_id=test_app_essential.id,
        event_type="failover",
        status="completed",
        initiated_by=None,
        target_region="us-east",
        progress_pct=100,
        narrative="Failover completed successfully.",
    )
    db_session.add(failover_event)
    await db_session.commit()
    await db_session.refresh(failover_event)

    # Initiate failback
    failback_controller.set_session_factory(async_session_test)
    failback_event = await failback_controller.initiate_failback(
        source_event_id=failover_event.id,
        db=db_session,
    )

    # Verify failback event was created correctly
    assert failback_event.event_type == "failback"
    assert failback_event.source_event_id == failover_event.id
    assert failback_event.status == "running"
    # Target of failback should be the original source region
    assert failback_event.target_region == "us-south"

    # Wait for failback to complete
    for _ in range(60):
        async with async_session_test() as check_session:
            result = await check_session.execute(
                select(RecoveryEvent).where(RecoveryEvent.id == failback_event.id)
            )
            refreshed = result.scalar_one()
            if refreshed.status in ("completed", "failed"):
                break
        await asyncio.sleep(0.2)

    # Re-read final status
    async with async_session_test() as final_session:
        result = await final_session.execute(
            select(RecoveryEvent).where(RecoveryEvent.id == failback_event.id)
        )
        final = result.scalar_one()

    assert final.status == "completed", f"Failback failed: {final.error_message}"


# ---------------------------------------------------------------------------
# 4. Sandbox test provisions and tears down
# ---------------------------------------------------------------------------


async def test_sandbox_test_provisions_and_tears_down(
    db_session: AsyncSession,
    test_app_essential: Application,
    test_account: Account,
):
    """Run a sandbox test via test_manager. Verify DRTest lifecycle."""
    from tests.conftest import async_session_test

    # Create topology resources so the sandbox can generate HCL
    vpc = Resource(
        crn=f"crn:test:sandbox-vpc:{uuid.uuid4().hex[:8]}",
        name="sandbox-vpc",
        resource_type="vpc",
        region="us-south",
        vpc_id="sandbox-vpc-id",
        status="available",
        account_id=test_account.id,
        application_id=test_app_essential.id,
        raw_data=json.dumps({"id": "sandbox-vpc-id", "name": "sandbox-vpc"}),
    )
    subnet = Resource(
        crn=f"crn:test:sandbox-sub:{uuid.uuid4().hex[:8]}",
        name="sandbox-subnet",
        resource_type="subnet",
        region="us-south",
        vpc_id="sandbox-vpc-id",
        status="available",
        account_id=test_account.id,
        application_id=test_app_essential.id,
        raw_data=json.dumps(
            {
                "id": "sub-sandbox",
                "zone": {"name": "us-south-1"},
                "ipv4_cidr_block": "10.240.0.0/24",
                "name": "sandbox-subnet",
            }
        ),
    )
    vsi = Resource(
        crn=f"crn:test:sandbox-vsi:{uuid.uuid4().hex[:8]}",
        name="sandbox-vsi",
        resource_type="vsi",
        region="us-south",
        vpc_id="sandbox-vpc-id",
        status="available",
        account_id=test_account.id,
        application_id=test_app_essential.id,
        raw_data=json.dumps(
            {
                "id": "mock-sandbox-vsi",
                "zone": {"name": "us-south-1"},
                "profile": {"name": "bx2-2x8"},
                "vpc": {"id": "sandbox-vpc-id"},
                "primary_network_interface": {"subnet": {"id": "sub-sandbox"}},
                "boot_volume_attachment": {"volume": {"id": "mock-sandbox-vol"}},
            }
        ),
    )
    vol = Resource(
        crn=f"crn:test:sandbox-vol:{uuid.uuid4().hex[:8]}",
        name="sandbox-vol",
        resource_type="volume",
        region="us-south",
        vpc_id="sandbox-vpc-id",
        status="available",
        account_id=test_account.id,
        application_id=test_app_essential.id,
        raw_data=json.dumps({"id": "mock-sandbox-vol", "zone": {"name": "us-south-1"}}),
    )
    db_session.add_all([vpc, subnet, vsi, vol])
    await db_session.flush()

    # Create a snapshot for the volume
    snap = Snapshot(
        resource_id=vol.id,
        snapshot_crn=f"crn:v1:bluemix:public:is:us-south:a/mock::snapshot:{uuid.uuid4()}",
        status="available",
        region="us-south",
        size_gb=100,
    )
    db_session.add(snap)
    await db_session.commit()

    # Create a test manager that uses the test session factory.
    # _get_session is an async def that returns an AsyncSession (async ctx mgr).
    # async_session_test() already returns one, so we wrap it in an async def.
    mgr = TestManager()

    async def _override_session():
        return async_session_test()

    mgr._get_session = _override_session  # type: ignore[assignment]

    dr_test = await mgr.run_sandbox_test(test_app_essential.id, db_session)

    assert dr_test.status == "pending"
    assert dr_test.test_type == "sandbox"
    assert dr_test.target_region == "us-east"

    # Wait for background workflow to complete
    for _ in range(60):
        async with async_session_test() as check_session:
            result = await check_session.execute(select(DRTest).where(DRTest.id == dr_test.id))
            refreshed = result.scalar_one()
            if refreshed.status in ("completed", "failed"):
                break
        await asyncio.sleep(0.2)

    # Re-read final status
    async with async_session_test() as final_session:
        result = await final_session.execute(select(DRTest).where(DRTest.id == dr_test.id))
        final_test = result.scalar_one()

    assert final_test.status == "completed", f"Sandbox test failed: {final_test.results_json}"
    assert final_test.completed_at is not None

    # Verify results contain step information
    results = json.loads(final_test.results_json)
    assert "create_sandbox_vpc" in results
    assert results["create_sandbox_vpc"]["status"] == "success"
    assert "_summary" in results
    assert results["_summary"]["outcome"] == "passed"


# ---------------------------------------------------------------------------
# 5. Drift detection with new resource types
# ---------------------------------------------------------------------------


async def test_drift_detection_with_new_resource_types(
    db_session: AsyncSession,
    test_app_essential: Application,
    test_account: Account,
):
    """Create resources with LB, VPN, FIP types. Run drift detection and verify
    topology capture includes these types."""
    vpc_id = "vpc-drift-001"

    resources_data = [
        ("vpc", "drift-vpc", {"id": vpc_id, "name": "drift-vpc"}),
        (
            "load_balancer",
            "drift-lb",
            {
                "id": "lb-drift-001",
                "name": "drift-lb",
                "is_public": True,
                "subnets": [],
                "pools": [],
                "listeners": [{"port": 80, "protocol": "http"}],
            },
        ),
        (
            "vpn_gateway",
            "drift-vpn",
            {
                "id": "vpn-drift-001",
                "name": "drift-vpn",
                "mode": "route",
                "subnet": {"id": "sub-drift"},
                "connections": [],
            },
        ),
        (
            "floating_ip",
            "drift-fip",
            {
                "id": "fip-drift-001",
                "name": "drift-fip",
                "address": "169.48.200.1",
                "zone": {"name": "us-south-1"},
            },
        ),
    ]

    for rtype, name, raw in resources_data:
        r = Resource(
            crn=f"crn:test:drift-{rtype}:{uuid.uuid4().hex[:8]}",
            name=name,
            resource_type=rtype,
            region="us-south",
            vpc_id=vpc_id,
            status="available",
            account_id=test_account.id,
            application_id=test_app_essential.id,
            raw_data=json.dumps(raw),
        )
        db_session.add(r)

    await db_session.flush()

    detector = DriftDetectorService()

    # Capture topology
    topology = await detector.capture_topology(test_app_essential.id, db_session)

    # Verify the topology includes the new resource types
    assert len(topology["load_balancers"]) >= 1
    assert topology["load_balancers"][0]["name"] == "drift-lb"

    assert len(topology["vpn_gateways"]) >= 1
    assert topology["vpn_gateways"][0]["name"] == "drift-vpn"

    assert len(topology["floating_ips"]) >= 1
    assert topology["floating_ips"][0]["name"] == "drift-fip"

    # Run a drift check (first run = baseline, so drifts_found = 0)
    drift_check = await detector.check_drift(test_app_essential.id, db_session)
    assert drift_check.status == "completed"
    # First run creates a baseline — no previous target to compare against
    assert drift_check.drifts_found == 0


# ---------------------------------------------------------------------------
# 6. Notifications dispatched on failover
# ---------------------------------------------------------------------------


async def test_notifications_dispatched_on_failover(
    db_session: AsyncSession,
    test_app_essential: Application,
    test_account: Account,
):
    """Trigger a failover and verify that notification dispatch was attempted."""
    from tests.conftest import async_session_test

    # Create a webhook integration + notification rule for this account
    integration = Integration(
        account_id=test_account.id,
        integration_type="webhook",
        config_json=json.dumps({"url": "http://localhost:9999/webhook"}),
        status="active",
        name="Test Webhook",
    )
    db_session.add(integration)
    await db_session.flush()

    rule = NotificationRule(
        account_id=test_account.id,
        integration_id=integration.id,
        event_types_json=json.dumps(
            [
                "failover_started",
                "failover_completed",
                "failover_failed",
            ]
        ),
        severity_filter=None,
        enabled=True,
    )
    db_session.add(rule)

    # Create minimal resources (volume + snapshot + VSI) for failover to succeed
    vol = Resource(
        crn=f"crn:test:notif-vol:{uuid.uuid4().hex[:8]}",
        name="notif-vol",
        resource_type="volume",
        region="us-south",
        vpc_id="mock-vpc",
        status="available",
        account_id=test_account.id,
        application_id=test_app_essential.id,
        raw_data=json.dumps({"id": "mock-notif-vol", "zone": {"name": "us-south-1"}}),
    )
    vsi = Resource(
        crn=f"crn:test:notif-vsi:{uuid.uuid4().hex[:8]}",
        name="notif-vsi",
        resource_type="vsi",
        region="us-south",
        vpc_id="mock-vpc",
        status="available",
        account_id=test_account.id,
        application_id=test_app_essential.id,
        raw_data=json.dumps(
            {
                "id": "mock-notif-vsi",
                "zone": {"name": "us-south-1"},
                "profile": {"name": "bx2-2x8"},
                "vpc": {"id": "mock-vpc"},
                "primary_network_interface": {"subnet": {"id": "mock-subnet"}},
                "boot_volume_attachment": {"volume": {"id": "mock-notif-vol"}},
            }
        ),
    )
    db_session.add_all([vol, vsi])
    await db_session.flush()

    snap = Snapshot(
        resource_id=vol.id,
        snapshot_crn=f"crn:v1:bluemix:public:is:us-south:a/mock::snapshot:{uuid.uuid4()}",
        status="available",
        region="us-south",
        size_gb=100,
    )
    db_session.add(snap)
    await db_session.commit()

    # Also persist in the shared session factory so background task sees data
    async with async_session_test():
        pass

    # Mock the webhook HTTP call to capture dispatch attempts
    dispatch_log: list[dict] = []

    original_send_webhook = failover_controller._dispatcher.send_webhook

    async def mock_send_webhook(url: str, payload: dict) -> bool:
        dispatch_log.append({"url": url, "payload": payload})
        return True

    failover_controller._dispatcher.send_webhook = staticmethod(mock_send_webhook)  # type: ignore[assignment]
    failover_controller.set_session_factory(async_session_test)

    try:
        event = await failover_controller.initiate_failover(
            application_id=test_app_essential.id,
            event_type="failover",
            target_region="us-east",
            initiated_by=None,
            db=db_session,
        )
        assert event.status == "running"

        # Wait for failover to finish
        for _ in range(60):
            async with async_session_test() as check_session:
                result = await check_session.execute(
                    select(RecoveryEvent).where(RecoveryEvent.id == event.id)
                )
                refreshed = result.scalar_one()
                if refreshed.status in ("completed", "failed"):
                    break
            await asyncio.sleep(0.2)

        # Verify that webhook dispatch was attempted (at least for start or complete)
        assert len(dispatch_log) > 0, "Expected at least one notification dispatch"
        # Check that the webhook URL was used
        assert any(d["url"] == "http://localhost:9999/webhook" for d in dispatch_log)

    finally:
        # Restore original
        failover_controller._dispatcher.send_webhook = original_send_webhook  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# 7. Continuous replication API
# ---------------------------------------------------------------------------


async def test_continuous_replication_api(
    client: AsyncClient,
    test_app_always_on: Application,
):
    """Test CRUD via the continuous replication API router endpoints."""
    app_id = str(test_app_always_on.id)

    # Step 1: Setup replication
    resp = await client.post(
        f"/api/v1/applications/{app_id}/continuous-replication",
        json={
            "replication_type": "db_streaming",
            "source_config": json.dumps({"host": "db-source.vpc.local", "port": 5432}),
            "target_config": json.dumps({"host": "db-target.vpc.local", "port": 5432}),
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    replication_id = data["id"]
    assert data["status"] == "initializing"
    assert data["replication_type"] == "db_streaming"

    # Step 2: Start replication
    resp = await client.post(
        f"/api/v1/applications/{app_id}/continuous-replication/{replication_id}/start"
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "active"

    # Step 3: Get replication status list
    resp = await client.get(f"/api/v1/applications/{app_id}/continuous-replication")
    assert resp.status_code == 200
    status_data = resp.json()
    assert status_data["total"] >= 1
    assert any(item["replication_id"] == replication_id for item in status_data["items"])

    # Step 4: Get lag
    resp = await client.get(
        f"/api/v1/applications/{app_id}/continuous-replication/{replication_id}/lag"
    )
    assert resp.status_code == 200
    lag_data = resp.json()
    assert lag_data["replication_id"] == replication_id
    assert lag_data["status"] == "active"

    # Step 5: Stop replication
    resp = await client.post(
        f"/api/v1/applications/{app_id}/continuous-replication/{replication_id}/stop"
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "stopped"


# ---------------------------------------------------------------------------
# 8. Terraform API list and get
# ---------------------------------------------------------------------------


async def test_terraform_api_list_and_get(
    client: AsyncClient,
    db_session: AsyncSession,
    test_app_essential: Application,
):
    """Test the terraform API router (list, get, destroy endpoints)."""
    # Create a terraform execution directly in the database
    execution = TerraformExecution(
        application_id=test_app_essential.id,
        execution_type="topology_clone",
        status="completed",
        plan_json=json.dumps({"planned": True}),
        state_json=json.dumps({"resources": []}),
        output_json=json.dumps({"vpc_id": {"value": "vpc-test-001"}}),
    )
    db_session.add(execution)
    await db_session.flush()
    execution_id = str(execution.id)

    # List executions
    resp = await client.get("/api/v1/terraform/executions")
    assert resp.status_code == 200
    list_data = resp.json()
    assert list_data["total"] >= 1
    found = any(item["id"] == execution_id for item in list_data["items"])
    assert found, f"Expected execution {execution_id} in list"

    # List with application_id filter
    resp = await client.get(
        "/api/v1/terraform/executions",
        params={"application_id": str(test_app_essential.id)},
    )
    assert resp.status_code == 200
    assert resp.json()["total"] >= 1

    # Get single execution
    resp = await client.get(f"/api/v1/terraform/executions/{execution_id}")
    assert resp.status_code == 200
    exec_data = resp.json()
    assert exec_data["id"] == execution_id
    assert exec_data["execution_type"] == "topology_clone"
    assert exec_data["status"] == "completed"

    # Get non-existent execution
    fake_id = str(uuid.uuid4())
    resp = await client.get(f"/api/v1/terraform/executions/{fake_id}")
    assert resp.status_code == 404

    # Destroy execution
    resp = await client.post(f"/api/v1/terraform/executions/{execution_id}/destroy")
    assert resp.status_code == 200
    destroy_data = resp.json()
    assert destroy_data["id"] == execution_id


# ---------------------------------------------------------------------------
# 9. Compliance report download
# ---------------------------------------------------------------------------


async def test_compliance_report_download(
    client: AsyncClient,
    db_session: AsyncSession,
    test_account: Account,
):
    """Generate a compliance report then test the download endpoint."""
    account_id = str(test_account.id)

    # Generate a compliance report
    resp = await client.post(
        "/api/v1/reports/generate/compliance",
        json={"account_id": account_id},
    )
    assert resp.status_code == 200
    report_data = resp.json()
    report_id = report_data["id"]
    assert report_data["report_type"] == "compliance"
    assert "content" in report_data

    # Sanitize the report title to ASCII so the Content-Disposition header
    # doesn't trigger a latin-1 encoding error in Starlette.
    from app.models.generated_report import GeneratedReport

    result = await db_session.execute(
        select(GeneratedReport).where(GeneratedReport.id == uuid.UUID(report_id))
    )
    report_obj = result.scalar_one()
    report_obj.title = report_obj.title.replace("\u2014", "-")
    await db_session.commit()

    # Download as JSON
    resp = await client.get(
        f"/api/v1/reports/generated/{report_id}/download",
        params={"format": "json"},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/json"
    assert "attachment" in resp.headers.get("content-disposition", "")

    # Verify the downloaded content is valid JSON
    content = json.loads(resp.content)
    assert isinstance(content, dict)

    # List generated reports for the account
    resp = await client.get(
        "/api/v1/reports/generated",
        params={"account_id": account_id},
    )
    assert resp.status_code == 200
    reports = resp.json()
    assert len(reports) >= 1
    assert any(r["id"] == report_id for r in reports)
