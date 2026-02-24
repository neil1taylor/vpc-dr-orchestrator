"""Tests for the CostEstimator service and cost-related API endpoints."""

import json
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application
from app.models.resource import Resource
from app.models.snapshot import Snapshot
from app.services.cost import PRICING, TIER_INFRA, CostEstimator


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Cost Test Account",
        ibm_cloud_account_id=f"cost-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="encrypted",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def essential_app(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="Essential App",
        tier="essential",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.fixture
async def critical_app(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="Critical App",
        tier="critical",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.fixture
async def app_with_resources(
    db_session: AsyncSession, account: Account
) -> Application:
    """Application with volumes and VSIs for cost testing."""
    app = Application(
        name="Costed App",
        tier="business",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()

    # Add a VSI resource with vcpu info in raw_data
    vsi = Resource(
        crn=f"crn:v1:vsi:{uuid.uuid4()}",
        name="test-vsi-01",
        resource_type="vsi",
        region="us-south",
        vpc_id="vpc-001",
        status="running",
        application_id=app.id,
        account_id=account.id,
        raw_data=json.dumps({"vcpu": {"count": 4}}),
    )
    db_session.add(vsi)

    # Add a volume resource with capacity info in raw_data
    vol = Resource(
        crn=f"crn:v1:volume:{uuid.uuid4()}",
        name="test-vol-01",
        resource_type="volume",
        region="us-south",
        vpc_id="vpc-001",
        status="available",
        application_id=app.id,
        account_id=account.id,
        raw_data=json.dumps({"capacity": 200}),
    )
    db_session.add(vol)
    await db_session.flush()

    # Add a snapshot for the volume
    snap = Snapshot(
        resource_id=vol.id,
        snapshot_crn=f"crn:v1:snap:{uuid.uuid4()}",
        status="available",
        region="us-south",
        size_gb=50,
    )
    db_session.add(snap)
    await db_session.flush()

    return app


cost_estimator = CostEstimator()


# ---------- Service-level tests ----------


async def test_estimate_no_resources(db_session: AsyncSession, essential_app: Application):
    """An application with no resources should have 0 total cost."""
    result = await cost_estimator.estimate(essential_app.id, db_session)
    assert result["total_monthly"] == 0
    assert result["application_name"] == "Essential App"
    assert result["tier"] == "essential"


async def test_estimate_not_found(db_session: AsyncSession):
    """Estimating a nonexistent application returns an error dict."""
    fake_id = uuid.uuid4()
    result = await cost_estimator.estimate(fake_id, db_session)
    assert result["total_monthly"] == 0
    assert "error" in result


async def test_estimate_with_volumes_shows_snapshot_cost(
    db_session: AsyncSession, app_with_resources: Application
):
    """An app with volumes and snapshots should include snapshot storage cost."""
    result = await cost_estimator.estimate(app_with_resources.id, db_session)
    assert result["total_monthly"] > 0
    breakdown = result["breakdown"]
    assert "snapshot_storage" in breakdown
    # We stored a 50 GB snapshot, so storage cost = 50 * 0.10 = 5.0
    assert breakdown["snapshot_storage"]["monthly"] == 50 * PRICING["snapshot_storage_per_gb"]


async def test_estimate_essential_no_standby(
    db_session: AsyncSession, account: Account
):
    """Essential tier should not include standby infrastructure costs."""
    app = Application(
        name="Essential No Standby",
        tier="essential",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()

    # Add a VSI resource
    vsi = Resource(
        crn=f"crn:v1:vsi:{uuid.uuid4()}",
        name="ess-vsi",
        resource_type="vsi",
        region="us-south",
        vpc_id="vpc-002",
        status="running",
        application_id=app.id,
        account_id=account.id,
        raw_data=json.dumps({"vcpu": {"count": 2}}),
    )
    db_session.add(vsi)
    await db_session.flush()

    result = await cost_estimator.estimate(app.id, db_session)
    breakdown = result["breakdown"]
    assert "standby_infrastructure" not in breakdown
    assert "standby_volumes" not in breakdown
    assert TIER_INFRA["essential"]["has_standby"] is False


async def test_estimate_critical_has_standby(
    db_session: AsyncSession, account: Account
):
    """Critical tier should include standby infrastructure (stopped VSIs)."""
    app = Application(
        name="Critical Standby",
        tier="critical",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()

    # Add a VSI with 4 vCPUs
    vsi = Resource(
        crn=f"crn:v1:vsi:{uuid.uuid4()}",
        name="crit-vsi",
        resource_type="vsi",
        region="us-south",
        vpc_id="vpc-003",
        status="running",
        application_id=app.id,
        account_id=account.id,
        raw_data=json.dumps({"vcpu": {"count": 4}}),
    )
    db_session.add(vsi)

    # Add a volume with 100 GB capacity
    vol = Resource(
        crn=f"crn:v1:volume:{uuid.uuid4()}",
        name="crit-vol",
        resource_type="volume",
        region="us-south",
        vpc_id="vpc-003",
        status="available",
        application_id=app.id,
        account_id=account.id,
        raw_data=json.dumps({"capacity": 100}),
    )
    db_session.add(vol)
    await db_session.flush()

    result = await cost_estimator.estimate(app.id, db_session)
    breakdown = result["breakdown"]

    # Critical tier has standby (stopped VSIs)
    assert "standby_infrastructure" in breakdown
    assert "standby_volumes" in breakdown
    # 4 vCPUs * $25/vCPU = $100
    assert breakdown["standby_infrastructure"]["monthly"] == 4 * PRICING["vsi_standby_per_vcpu"]
    # 100 GB * $0.10/GB = $10
    assert breakdown["standby_volumes"]["monthly"] == 100 * PRICING["volume_per_gb"]


async def test_estimate_tier_comparison(
    db_session: AsyncSession, app_with_resources: Application
):
    """Tier comparison should return estimates for all four tiers."""
    comparisons = await cost_estimator.estimate_tier_comparison(
        app_with_resources.id, db_session
    )
    assert len(comparisons) == 4
    tiers_returned = [c["tier"] for c in comparisons]
    assert tiers_returned == ["essential", "business", "critical", "always_on"]

    # Exactly one should be marked as current (business)
    current = [c for c in comparisons if c["is_current"]]
    assert len(current) == 1
    assert current[0]["tier"] == "business"


async def test_estimate_tier_comparison_not_found(db_session: AsyncSession):
    """Tier comparison for nonexistent app returns empty list."""
    result = await cost_estimator.estimate_tier_comparison(uuid.uuid4(), db_session)
    assert result == []


# ---------- API endpoint tests ----------


async def test_api_cost_compare(client: AsyncClient, app_with_resources: Application):
    """GET /applications/{id}/cost/compare returns all tier comparisons."""
    resp = await client.get(f"/api/v1/applications/{app_with_resources.id}/cost/compare")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 4
    tiers = [c["tier"] for c in data]
    assert "essential" in tiers
    assert "business" in tiers
    assert "critical" in tiers
    assert "always_on" in tiers


async def test_api_cost_compare_not_found(client: AsyncClient):
    """GET /applications/{id}/cost/compare for unknown app returns 404."""
    fake_id = uuid.uuid4()
    resp = await client.get(f"/api/v1/applications/{fake_id}/cost/compare")
    assert resp.status_code == 404


async def test_api_cost_summary(client: AsyncClient, app_with_resources: Application):
    """GET /reports/cost-summary returns aggregate cost data."""
    resp = await client.get("/api/v1/reports/cost-summary")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_monthly" in data
    assert "application_costs" in data
    assert isinstance(data["application_costs"], list)
    assert len(data["application_costs"]) >= 1
    # Each application cost has required fields
    cost = data["application_costs"][0]
    assert "application_id" in cost
    assert "total_monthly" in cost
    assert "breakdown" in cost


async def test_api_cost_summary_empty(client: AsyncClient):
    """GET /reports/cost-summary with no apps returns zero total."""
    resp = await client.get("/api/v1/reports/cost-summary")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_monthly"] == 0
    assert data["application_costs"] == []


async def test_api_application_cost(client: AsyncClient, app_with_resources: Application):
    """GET /applications/{id}/cost returns a cost estimate."""
    resp = await client.get(f"/api/v1/applications/{app_with_resources.id}/cost")
    assert resp.status_code == 200
    data = resp.json()
    assert data["application_name"] == "Costed App"
    assert data["tier"] == "business"
    assert data["total_monthly"] >= 0
    assert data["currency"] == "USD"
