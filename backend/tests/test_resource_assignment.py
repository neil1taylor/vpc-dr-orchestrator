import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application
from app.models.resource import Resource

pytestmark = pytest.mark.asyncio


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Assignment Account",
        ibm_cloud_account_id=f"assign-{uuid.uuid4().hex[:8]}",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def other_account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Other Account",
        ibm_cloud_account_id=f"other-{uuid.uuid4().hex[:8]}",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def application(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="Test App",
        tier="essential",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.fixture
async def resources(db_session: AsyncSession, account: Account) -> list[Resource]:
    items = []
    for rtype, name in [
        ("vsi", "web-server-01"),
        ("vsi", "app-server-01"),
        ("volume", "boot-vol-01"),
        ("volume", "data-vol-01"),
    ]:
        r = Resource(
            crn=f"crn:test:assign-{uuid.uuid4().hex[:8]}",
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


@pytest.fixture
async def other_resource(db_session: AsyncSession, other_account: Account) -> Resource:
    r = Resource(
        crn=f"crn:test:other-{uuid.uuid4().hex[:8]}",
        name="other-server",
        resource_type="vsi",
        region="us-south",
        vpc_id="vpc-999",
        status="available",
        account_id=other_account.id,
    )
    db_session.add(r)
    await db_session.flush()
    return r


async def test_assign_resources(
    client: AsyncClient, application: Application, resources: list[Resource]
):
    resource_ids = [str(r.id) for r in resources[:2]]
    resp = await client.post(
        f"/api/v1/applications/{application.id}/resources",
        json={"resource_ids": resource_ids},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    for item in data:
        assert item["application_id"] == str(application.id)


async def test_unassign_resource(
    client: AsyncClient, application: Application, resources: list[Resource]
):
    # First assign
    resource_ids = [str(resources[0].id)]
    await client.post(
        f"/api/v1/applications/{application.id}/resources",
        json={"resource_ids": resource_ids},
    )

    # Then unassign
    resp = await client.delete(
        f"/api/v1/applications/{application.id}/resources/{resources[0].id}"
    )
    assert resp.status_code == 200
    assert resp.json()["message"] == "Resource unassigned"

    # Verify resource is unassigned
    resp = await client.get(f"/api/v1/resources/{resources[0].id}")
    assert resp.json()["application_id"] is None


async def test_confidence_score_updates_after_assignment(
    client: AsyncClient, application: Application, resources: list[Resource]
):
    # Initially confidence should be 0
    resp = await client.get(f"/api/v1/applications/{application.id}")
    assert resp.json()["confidence_score"] == 0

    # Assign VSI + volume resources
    resource_ids = [str(r.id) for r in resources]  # 2 VSIs + 2 volumes
    await client.post(
        f"/api/v1/applications/{application.id}/resources",
        json={"resource_ids": resource_ids},
    )

    # Check confidence increased
    resp = await client.get(f"/api/v1/applications/{application.id}")
    score = resp.json()["confidence_score"]
    # Should have: 30 (has resources) + 20 (target region) + 25 (diversity) + coverage
    assert score >= 75


async def test_confidence_decreases_after_unassignment(
    client: AsyncClient, application: Application, resources: list[Resource]
):
    # Assign all
    resource_ids = [str(r.id) for r in resources]
    await client.post(
        f"/api/v1/applications/{application.id}/resources",
        json={"resource_ids": resource_ids},
    )
    resp = await client.get(f"/api/v1/applications/{application.id}")
    score_before = resp.json()["confidence_score"]

    # Unassign all
    for r in resources:
        await client.delete(
            f"/api/v1/applications/{application.id}/resources/{r.id}"
        )

    resp = await client.get(f"/api/v1/applications/{application.id}")
    score_after = resp.json()["confidence_score"]
    assert score_after < score_before


async def test_reassign_resource(
    client: AsyncClient,
    application: Application,
    resources: list[Resource],
    db_session: AsyncSession,
    account: Account,
):
    """Assigning an already-assigned resource to a different app should work."""
    # Create second app
    app2_resp = await client.post(
        "/api/v1/applications",
        json={
            "name": "App Two",
            "tier": "business",
            "source_region": "us-south",
            "target_region": "eu-gb",
            "account_id": str(account.id),
        },
    )
    app2_id = app2_resp.json()["id"]

    # Assign to first app
    await client.post(
        f"/api/v1/applications/{application.id}/resources",
        json={"resource_ids": [str(resources[0].id)]},
    )

    # Reassign to second app
    resp = await client.post(
        f"/api/v1/applications/{app2_id}/resources",
        json={"resource_ids": [str(resources[0].id)]},
    )
    assert resp.status_code == 200
    assert resp.json()[0]["application_id"] == app2_id


async def test_cannot_assign_cross_account_resource(
    client: AsyncClient,
    application: Application,
    other_resource: Resource,
):
    """Resources from a different account should be rejected."""
    resp = await client.post(
        f"/api/v1/applications/{application.id}/resources",
        json={"resource_ids": [str(other_resource.id)]},
    )
    assert resp.status_code == 400
    assert "different account" in resp.json()["detail"]


async def test_assign_nonexistent_resource(
    client: AsyncClient, application: Application
):
    resp = await client.post(
        f"/api/v1/applications/{application.id}/resources",
        json={"resource_ids": [str(uuid.uuid4())]},
    )
    assert resp.status_code == 404


async def test_assign_to_nonexistent_application(client: AsyncClient):
    resp = await client.post(
        f"/api/v1/applications/{uuid.uuid4()}/resources",
        json={"resource_ids": [str(uuid.uuid4())]},
    )
    assert resp.status_code == 404


async def test_unassign_not_found(client: AsyncClient, application: Application):
    resp = await client.delete(
        f"/api/v1/applications/{application.id}/resources/{uuid.uuid4()}"
    )
    assert resp.status_code == 404
