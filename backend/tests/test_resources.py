import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.resource import Resource

pytestmark = pytest.mark.asyncio


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Resource Account",
        ibm_cloud_account_id=f"res-{uuid.uuid4().hex[:8]}",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def resources(db_session: AsyncSession, account: Account) -> list[Resource]:
    """Create a set of test resources."""
    items = []
    for i, (rtype, name) in enumerate(
        [
            ("vsi", "web-server-01"),
            ("vsi", "app-server-01"),
            ("volume", "boot-vol-01"),
            ("subnet", "prod-subnet-01"),
        ]
    ):
        r = Resource(
            crn=f"crn:test:resource-{uuid.uuid4().hex[:8]}",
            name=name,
            resource_type=rtype,
            region="us-south",
            vpc_id="vpc-001",
            status="available",
            account_id=account.id,
        )
        db_session.add(r)
        items.append(r)
    await db_session.flush()
    return items


async def test_list_resources_empty(client: AsyncClient):
    resp = await client.get("/api/v1/resources")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 0
    assert data["items"] == []


async def test_list_resources_with_data(client: AsyncClient, resources: list[Resource]):
    resp = await client.get("/api/v1/resources")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 4
    assert len(data["items"]) == 4


async def test_filter_by_resource_type(client: AsyncClient, resources: list[Resource]):
    resp = await client.get("/api/v1/resources?resource_type=vsi")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 2
    for item in data["items"]:
        assert item["resource_type"] == "vsi"


async def test_filter_by_region(client: AsyncClient, resources: list[Resource]):
    resp = await client.get("/api/v1/resources?region=eu-de")
    assert resp.status_code == 200
    assert resp.json()["total"] == 0

    resp = await client.get("/api/v1/resources?region=us-south")
    assert resp.status_code == 200
    assert resp.json()["total"] == 4


async def test_filter_unassigned(client: AsyncClient, resources: list[Resource]):
    resp = await client.get("/api/v1/resources?unassigned=true")
    assert resp.status_code == 200
    assert resp.json()["total"] == 4  # none assigned yet


async def test_get_resource(client: AsyncClient, resources: list[Resource]):
    r = resources[0]
    resp = await client.get(f"/api/v1/resources/{r.id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == r.name
    assert data["account_id"] == str(r.account_id)


async def test_get_resource_not_found(client: AsyncClient):
    resp = await client.get(f"/api/v1/resources/{uuid.uuid4()}")
    assert resp.status_code == 404


async def test_filter_by_account_id(
    client: AsyncClient, resources: list[Resource], account: Account
):
    resp = await client.get(f"/api/v1/resources?account_id={account.id}")
    assert resp.status_code == 200
    assert resp.json()["total"] == 4

    # Different account
    resp = await client.get(f"/api/v1/resources?account_id={uuid.uuid4()}")
    assert resp.status_code == 200
    assert resp.json()["total"] == 0


async def test_pagination(client: AsyncClient, resources: list[Resource]):
    resp = await client.get("/api/v1/resources?page=1&page_size=2")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 4
    assert len(data["items"]) == 2
    assert data["page"] == 1
    assert data["page_size"] == 2
