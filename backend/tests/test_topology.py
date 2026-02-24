"""Tests for the TopologyCloner service and clone-topology API endpoint."""

import json
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application
from app.models.resource import Resource
from app.services.topology import ZONE_REMAP, TopologyCloner, _remap_zone


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Topology Test Account",
        ibm_cloud_account_id=f"topo-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="encrypted",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def app_no_resources(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="Empty Topology App",
        tier="business",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.fixture
async def app_with_topology(db_session: AsyncSession, account: Account) -> Application:
    """Application with VPC, subnets, and security groups for topology cloning."""
    app = Application(
        name="Topology App",
        tier="business",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()

    vpc_id = "vpc-topo-001"

    # VPC resource
    vpc = Resource(
        crn=f"crn:v1:vpc:{uuid.uuid4()}",
        name="prod-vpc",
        resource_type="vpc",
        region="us-south",
        vpc_id=vpc_id,
        status="available",
        application_id=app.id,
        account_id=account.id,
        raw_data=json.dumps({"id": vpc_id, "name": "prod-vpc"}),
    )
    db_session.add(vpc)

    # Subnet resources
    for i, zone in enumerate(["us-south-1", "us-south-2"]):
        subnet = Resource(
            crn=f"crn:v1:subnet:{uuid.uuid4()}",
            name=f"prod-subnet-{i}",
            resource_type="subnet",
            region="us-south",
            vpc_id=vpc_id,
            status="available",
            application_id=app.id,
            account_id=account.id,
            raw_data=json.dumps({
                "zone": {"name": zone},
                "ipv4_cidr_block": f"10.240.{i * 64}.0/24",
                "name": f"prod-subnet-{i}",
            }),
        )
        db_session.add(subnet)

    # Security group with rules
    sg = Resource(
        crn=f"crn:v1:sg:{uuid.uuid4()}",
        name="prod-sg-web",
        resource_type="security_group",
        region="us-south",
        vpc_id=vpc_id,
        status="available",
        application_id=app.id,
        account_id=account.id,
        raw_data=json.dumps({
            "name": "prod-sg-web",
            "rules": [
                {"direction": "inbound", "protocol": "tcp", "port_min": 443, "port_max": 443},
                {"direction": "inbound", "protocol": "tcp", "port_min": 80, "port_max": 80},
            ],
        }),
    )
    db_session.add(sg)
    await db_session.flush()

    return app


topology_cloner = TopologyCloner()


# ---------- Zone remapping tests ----------


def test_zone_remap_us_south_to_us_east():
    """us-south zones should remap to us-east zones."""
    assert _remap_zone("us-south-1", "us-east") == "us-east-1"
    assert _remap_zone("us-south-2", "us-east") == "us-east-2"
    assert _remap_zone("us-south-3", "us-east") == "us-east-3"


def test_zone_remap_eu_gb_to_eu_de():
    """eu-gb zones should remap to eu-de zones."""
    assert _remap_zone("eu-gb-1", "eu-de") == "eu-de-1"
    assert _remap_zone("eu-gb-2", "eu-de") == "eu-de-2"
    assert _remap_zone("eu-gb-3", "eu-de") == "eu-de-3"


def test_zone_remap_reverse():
    """Reverse mappings should also work."""
    assert _remap_zone("us-east-1", "us-south") == "us-south-1"
    assert _remap_zone("eu-de-1", "eu-gb") == "eu-gb-1"
    assert _remap_zone("au-syd-1", "jp-tok") == "jp-tok-1"


def test_zone_remap_unknown_falls_back():
    """Unknown zones should fall back to target-region-suffix pattern."""
    result = _remap_zone("ca-tor-1", "us-south")
    assert result == "us-south-1"


def test_zone_remap_all_entries_in_map():
    """Every source zone in ZONE_REMAP should produce a valid mapping."""
    for source_zone, expected_target in ZONE_REMAP.items():
        result = _remap_zone(source_zone, expected_target.rsplit("-", 1)[0])
        assert result == expected_target


# ---------- Service-level tests ----------


async def test_clone_topology_no_resources(
    db_session: AsyncSession, app_no_resources: Application
):
    """Cloning topology with no resources returns no_resources status."""
    result = await topology_cloner.clone_topology(
        app_no_resources.id, "us-east", db_session
    )
    assert result["status"] == "no_resources"
    assert result["terraform_hcl"] == ""


async def test_clone_topology_not_found(db_session: AsyncSession):
    """Cloning topology for nonexistent app returns error."""
    result = await topology_cloner.clone_topology(
        uuid.uuid4(), "us-east", db_session
    )
    assert "error" in result


async def test_clone_topology_generates_valid_hcl(
    db_session: AsyncSession, app_with_topology: Application
):
    """Cloning topology with resources generates valid Terraform HCL."""
    result = await topology_cloner.clone_topology(
        app_with_topology.id, "us-east", db_session
    )
    assert result["status"] == "generated"
    assert result["source_region"] == "us-south"
    assert result["target_region"] == "us-east"

    hcl = result["terraform_hcl"]
    assert len(hcl) > 0

    # Provider block
    assert 'provider "ibm"' in hcl
    assert 'region = "us-east"' in hcl

    # VPC resource
    assert 'resource "ibm_is_vpc"' in hcl
    assert "prod-vpc-dr" in hcl

    # Subnet resources
    assert 'resource "ibm_is_subnet"' in hcl
    assert "prod-subnet-0-dr" in hcl
    assert "prod-subnet-1-dr" in hcl

    # Zones should be remapped to us-east
    assert "us-east-1" in hcl
    assert "us-east-2" in hcl
    assert "us-south-1" not in hcl  # source zones should not appear

    # Security group resource
    assert 'resource "ibm_is_security_group"' in hcl
    assert "prod-sg-web-dr" in hcl

    # Security group rules
    assert 'resource "ibm_is_security_group_rule"' in hcl
    assert "port_min = 443" in hcl
    assert "port_max = 443" in hcl
    assert "port_min = 80" in hcl

    # DR tags
    assert "dr-orchestrator" in hcl
    assert "dr-clone" in hcl


async def test_clone_topology_resource_counts(
    db_session: AsyncSession, app_with_topology: Application
):
    """Resource counts in clone output should match input."""
    result = await topology_cloner.clone_topology(
        app_with_topology.id, "us-east", db_session
    )
    counts = result["resources_cloned"]
    assert counts["vpcs"] == 1
    assert counts["subnets"] == 2
    assert counts["security_groups"] == 1


async def test_clone_topology_terraform_required_providers(
    db_session: AsyncSession, app_with_topology: Application
):
    """Generated HCL should include the required terraform provider block."""
    result = await topology_cloner.clone_topology(
        app_with_topology.id, "us-east", db_session
    )
    hcl = result["terraform_hcl"]
    assert "required_providers" in hcl
    assert "IBM-Cloud/ibm" in hcl
    assert "~> 1.60" in hcl


async def test_clone_topology_cidr_preserved(
    db_session: AsyncSession, app_with_topology: Application
):
    """CIDR blocks from source subnets should be preserved in cloned output."""
    result = await topology_cloner.clone_topology(
        app_with_topology.id, "us-east", db_session
    )
    hcl = result["terraform_hcl"]
    assert "10.240.0.0/24" in hcl
    assert "10.240.64.0/24" in hcl


# ---------- API endpoint tests ----------


async def test_api_clone_topology(client: AsyncClient, app_with_topology: Application):
    """POST /applications/{id}/clone-topology returns generated Terraform."""
    resp = await client.post(
        f"/api/v1/applications/{app_with_topology.id}/clone-topology"
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "generated"
    assert "terraform_hcl" in data
    assert data["target_region"] == "us-east"
    assert data["resources_cloned"]["vpcs"] >= 1


async def test_api_clone_topology_not_found(client: AsyncClient):
    """POST /applications/{id}/clone-topology for unknown app returns 404."""
    fake_id = uuid.uuid4()
    resp = await client.post(f"/api/v1/applications/{fake_id}/clone-topology")
    assert resp.status_code == 404


async def test_api_clone_topology_no_resources(
    client: AsyncClient, app_no_resources: Application
):
    """POST /applications/{id}/clone-topology with no resources returns no_resources."""
    resp = await client.post(
        f"/api/v1/applications/{app_no_resources.id}/clone-topology"
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "no_resources"
