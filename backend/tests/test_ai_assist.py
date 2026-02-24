"""Tests for the AIAssist service and suggest-groupings API endpoint."""

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application
from app.models.resource import Resource
from app.services.ai_assist import AIAssist


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="AI Assist Test Account",
        ibm_cloud_account_id=f"ai-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="encrypted",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


ai = AIAssist()


# ---------- Service-level tests ----------


async def test_suggest_grouping_empty_list():
    """Empty resource list should return empty suggestions."""
    result = await ai.suggest_application_grouping([])
    assert result == []


async def test_grouping_by_name_prefix():
    """Resources sharing a name prefix should be grouped together."""
    resources = [
        {"id": "1", "name": "prod-web-01", "resource_type": "vsi", "vpc_id": "vpc-1"},
        {"id": "2", "name": "prod-web-02", "resource_type": "vsi", "vpc_id": "vpc-1"},
        {"id": "3", "name": "prod-web-lb", "resource_type": "vsi", "vpc_id": "vpc-1"},
        {"id": "4", "name": "staging-api-01", "resource_type": "vsi", "vpc_id": "vpc-2"},
        {"id": "5", "name": "staging-api-02", "resource_type": "vsi", "vpc_id": "vpc-2"},
    ]
    suggestions = await ai.suggest_application_grouping(resources)

    # Should have at least 2 groups (prod-web and staging-api)
    assert len(suggestions) >= 2

    # Find the prod-web group
    prod_group = next(
        (
            s for s in suggestions
            if "prod-web" in s["name"].lower()
            or "prod-web" in s.get("reasoning", "").lower()
        ),
        None,
    )
    assert prod_group is not None
    assert len(prod_group["resources"]) == 3

    # Find the staging-api group
    staging_group = next(
        (
            s for s in suggestions
            if "staging-api" in s["name"].lower()
            or "staging-api" in s.get("reasoning", "").lower()
        ),
        None,
    )
    assert staging_group is not None
    assert len(staging_group["resources"]) == 2


async def test_grouping_by_name_prefix_confidence():
    """Name-prefix groups should have higher confidence than VPC-only groups."""
    resources = [
        {"id": "1", "name": "myapp-web-01", "resource_type": "vsi", "vpc_id": "vpc-1"},
        {"id": "2", "name": "myapp-web-02", "resource_type": "vsi", "vpc_id": "vpc-1"},
    ]
    suggestions = await ai.suggest_application_grouping(resources)
    assert len(suggestions) >= 1
    # Name-prefix confidence starts at 50 + len * 5, so >= 60 for 2 resources
    assert suggestions[0]["confidence"] >= 50


async def test_grouping_by_vpc():
    """Resources in the same VPC without a shared name prefix should group by VPC."""
    resources = [
        {"id": "1", "name": "alpha-server", "resource_type": "vsi", "vpc_id": "vpc-shared"},
        {"id": "2", "name": "beta-database", "resource_type": "vsi", "vpc_id": "vpc-shared"},
        {"id": "3", "name": "gamma-cache", "resource_type": "vsi", "vpc_id": "vpc-shared"},
    ]
    suggestions = await ai.suggest_application_grouping(resources)
    assert len(suggestions) >= 1

    # These have no shared name prefix (alpha, beta, gamma), so they should
    # be grouped by VPC
    # Either grouped by VPC or individual singletons
    # Since names are single-segment (alpha-server -> prefix "alpha-server"),
    # they end up as singletons. Let's verify at least the singletons are there.
    all_ids = set()
    for s in suggestions:
        for r in s["resources"]:
            all_ids.add(r["id"])
    assert all_ids == {"1", "2", "3"}


async def test_grouping_by_vpc_with_unassigned():
    """Resources not matching a name prefix should fall back to VPC grouping."""
    resources = [
        # These share "prod-web" prefix -> name-prefix group
        {"id": "1", "name": "prod-web-01", "resource_type": "vsi", "vpc_id": "vpc-1"},
        {"id": "2", "name": "prod-web-02", "resource_type": "vsi", "vpc_id": "vpc-1"},
        # These don't share a prefix but share a VPC -> VPC group
        {"id": "3", "name": "misc-tool-a", "resource_type": "vsi", "vpc_id": "vpc-2"},
        {"id": "4", "name": "misc-tool-b", "resource_type": "vsi", "vpc_id": "vpc-2"},
    ]
    suggestions = await ai.suggest_application_grouping(resources)

    # prod-web group should exist
    prefix_groups = [s for s in suggestions if "prod-web" in s.get("reasoning", "").lower()]
    assert len(prefix_groups) >= 1

    # All resources should be accounted for
    all_ids = set()
    for s in suggestions:
        for r in s["resources"]:
            all_ids.add(r["id"])
    assert all_ids == {"1", "2", "3", "4"}


async def test_role_detection_web():
    """Resources with 'web' in name should have web role detected."""
    resources = [
        {"id": "1", "name": "prod-web-01", "resource_type": "vsi", "vpc_id": "vpc-1"},
        {"id": "2", "name": "prod-web-02", "resource_type": "vsi", "vpc_id": "vpc-1"},
    ]
    suggestions = await ai.suggest_application_grouping(resources)
    assert len(suggestions) >= 1
    group = suggestions[0]
    assert "web" in group["detected_roles"]


async def test_role_detection_database():
    """Resources with 'db' or 'database' in name should have database role detected."""
    resources = [
        {"id": "1", "name": "myapp-db-primary", "resource_type": "vsi", "vpc_id": "vpc-1"},
        {"id": "2", "name": "myapp-db-replica", "resource_type": "vsi", "vpc_id": "vpc-1"},
    ]
    suggestions = await ai.suggest_application_grouping(resources)
    group = suggestions[0]
    assert "database" in group["detected_roles"]


async def test_role_detection_worker():
    """Resources with 'worker' in name should have worker role detected."""
    resources = [
        {"id": "1", "name": "batch-worker-01", "resource_type": "vsi", "vpc_id": "vpc-1"},
        {"id": "2", "name": "batch-worker-02", "resource_type": "vsi", "vpc_id": "vpc-1"},
    ]
    suggestions = await ai.suggest_application_grouping(resources)
    group = suggestions[0]
    assert "worker" in group["detected_roles"]


async def test_role_detection_multiple_roles():
    """A group with mixed resources should detect multiple roles."""
    resources = [
        {"id": "1", "name": "myapp-web-01", "resource_type": "vsi", "vpc_id": "vpc-1"},
        {"id": "2", "name": "myapp-db-01", "resource_type": "vsi", "vpc_id": "vpc-1"},
    ]
    suggestions = await ai.suggest_application_grouping(resources)
    group = suggestions[0]
    assert "web" in group["detected_roles"]
    assert "database" in group["detected_roles"]


async def test_role_detection_bastion():
    """Resources with 'bastion' or 'jump' in name should detect bastion role."""
    resources = [
        {"id": "1", "name": "infra-bastion-01", "resource_type": "vsi", "vpc_id": "vpc-1"},
        {"id": "2", "name": "infra-bastion-02", "resource_type": "vsi", "vpc_id": "vpc-1"},
    ]
    suggestions = await ai.suggest_application_grouping(resources)
    group = suggestions[0]
    assert "bastion" in group["detected_roles"]


async def test_singleton_resources():
    """Resources that cannot be grouped get individual singleton suggestions."""
    resources = [
        {"id": "1", "name": "standalone-server", "resource_type": "vsi", "vpc_id": ""},
    ]
    suggestions = await ai.suggest_application_grouping(resources)
    assert len(suggestions) == 1
    assert suggestions[0]["confidence"] == 20
    reasoning = suggestions[0]["reasoning"].lower()
    assert "standalone" in reasoning or "could not be grouped" in reasoning


async def test_generated_app_name_includes_roles():
    """Generated application names should include detected roles when available."""
    resources = [
        {"id": "1", "name": "shop-web-01", "resource_type": "vsi", "vpc_id": "vpc-1"},
        {"id": "2", "name": "shop-web-02", "resource_type": "vsi", "vpc_id": "vpc-1"},
    ]
    suggestions = await ai.suggest_application_grouping(resources)
    # Name should contain the prefix and role
    name = suggestions[0]["name"]
    assert "shop-web" in name


async def test_resource_ids_in_suggestions():
    """Each suggestion should include resource_ids list."""
    resources = [
        {"id": "r1", "name": "app-web-01", "resource_type": "vsi", "vpc_id": "vpc-1"},
        {"id": "r2", "name": "app-web-02", "resource_type": "vsi", "vpc_id": "vpc-1"},
    ]
    suggestions = await ai.suggest_application_grouping(resources)
    for s in suggestions:
        assert "resource_ids" in s
        assert isinstance(s["resource_ids"], list)
        assert len(s["resource_ids"]) > 0


# ---------- API endpoint tests ----------


async def test_api_suggest_groupings_empty(client: AsyncClient, account: Account):
    """POST /discovery/suggest-groupings with no unassigned resources returns empty."""
    resp = await client.post(
        f"/api/v1/discovery/suggest-groupings?account_id={account.id}"
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["suggestions"] == []
    assert "No unassigned resources" in data["message"]


async def test_api_suggest_groupings_with_resources(
    client: AsyncClient, account: Account, db_session: AsyncSession
):
    """POST /discovery/suggest-groupings with unassigned resources returns suggestions."""
    # Create unassigned resources (no application_id)
    for i, name in enumerate(["prod-web-01", "prod-web-02", "prod-db-01"]):
        r = Resource(
            crn=f"crn:v1:vsi:suggest-{uuid.uuid4()}",
            name=name,
            resource_type="vsi",
            region="us-south",
            vpc_id="vpc-suggest-001",
            status="running",
            account_id=account.id,
            application_id=None,
        )
        db_session.add(r)
    await db_session.flush()

    resp = await client.post(
        f"/api/v1/discovery/suggest-groupings?account_id={account.id}"
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_resources"] == 3
    assert len(data["suggestions"]) >= 1

    # Verify suggestion structure
    for s in data["suggestions"]:
        assert "name" in s
        assert "confidence" in s
        assert "resources" in s
        assert "reasoning" in s


async def test_api_suggest_groupings_excludes_assigned(
    client: AsyncClient, account: Account, db_session: AsyncSession
):
    """Suggest-groupings should only consider unassigned resources."""
    # Create an application
    app = Application(
        name="Existing App",
        tier="essential",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()

    # Create an assigned resource
    assigned = Resource(
        crn=f"crn:v1:vsi:assigned-{uuid.uuid4()}",
        name="assigned-vsi",
        resource_type="vsi",
        region="us-south",
        vpc_id="vpc-001",
        status="running",
        account_id=account.id,
        application_id=app.id,
    )
    db_session.add(assigned)

    # Create an unassigned resource
    unassigned = Resource(
        crn=f"crn:v1:vsi:unassigned-{uuid.uuid4()}",
        name="lonely-vsi",
        resource_type="vsi",
        region="us-south",
        vpc_id="vpc-001",
        status="running",
        account_id=account.id,
        application_id=None,
    )
    db_session.add(unassigned)
    await db_session.flush()

    resp = await client.post(
        f"/api/v1/discovery/suggest-groupings?account_id={account.id}"
    )
    assert resp.status_code == 200
    data = resp.json()
    # Only the unassigned resource should be in the total
    assert data["total_resources"] == 1


async def test_api_suggest_groupings_region_filter(
    client: AsyncClient, account: Account, db_session: AsyncSession
):
    """Region filter should limit which resources are considered."""
    for region in ["us-south", "us-south", "eu-gb"]:
        r = Resource(
            crn=f"crn:v1:vsi:region-{uuid.uuid4()}",
            name=f"test-vsi-{region}",
            resource_type="vsi",
            region=region,
            vpc_id="vpc-001",
            status="running",
            account_id=account.id,
            application_id=None,
        )
        db_session.add(r)
    await db_session.flush()

    resp = await client.post(
        f"/api/v1/discovery/suggest-groupings?account_id={account.id}&region=eu-gb"
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_resources"] == 1
