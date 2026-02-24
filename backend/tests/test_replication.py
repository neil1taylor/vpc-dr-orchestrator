import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application
from app.models.resource import Resource


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Test Account",
        ibm_cloud_account_id=f"test-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="encrypted",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def app_with_volumes(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="Replication Test App",
        tier="business",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()

    # Add volume resources
    for i in range(2):
        vol = Resource(
            crn=f"crn:v1:volume:{uuid.uuid4()}",
            name=f"test-volume-{i}",
            resource_type="volume",
            region="us-south",
            vpc_id="vpc-001",
            status="available",
            application_id=app.id,
            account_id=account.id,
        )
        db_session.add(vol)
    await db_session.flush()
    return app


@pytest.mark.asyncio
async def test_create_schedule(client: AsyncClient, app_with_volumes: Application):
    resp = await client.post(
        "/api/v1/replication/schedules",
        json={"application_id": str(app_with_volumes.id)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["application_id"] == str(app_with_volumes.id)
    assert data["status"] == "active"
    # Business tier → RPO 4h
    assert data["rpo_target_hours"] == 4.0
    assert data["snapshot_interval_hours"] == 4.0
    assert data["next_snapshot_at"] is not None


@pytest.mark.asyncio
async def test_take_snapshot(client: AsyncClient, app_with_volumes: Application):
    # Create schedule first
    await client.post(
        "/api/v1/replication/schedules",
        json={"application_id": str(app_with_volumes.id)},
    )

    resp = await client.post(
        "/api/v1/replication/snapshots",
        json={"application_id": str(app_with_volumes.id)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2  # 2 volumes
    for snap in data:
        assert snap["status"] == "available"
        assert snap["region"] == "us-south"
        assert snap["captured_at"] is not None


@pytest.mark.asyncio
async def test_replication_status_protected(
    client: AsyncClient, app_with_volumes: Application
):
    # Create schedule and take snapshot
    await client.post(
        "/api/v1/replication/schedules",
        json={"application_id": str(app_with_volumes.id)},
    )
    await client.post(
        "/api/v1/replication/snapshots",
        json={"application_id": str(app_with_volumes.id)},
    )

    resp = await client.get(f"/api/v1/replication/{app_with_volumes.id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "protected"
    assert data["rpo_actual_hours"] is not None
    assert data["rpo_actual_hours"] < 1  # Just taken


@pytest.mark.asyncio
async def test_replication_status_unprotected(
    client: AsyncClient, app_with_volumes: Application
):
    resp = await client.get(f"/api/v1/replication/{app_with_volumes.id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "unprotected"
    assert data["rpo_actual_hours"] is None


@pytest.mark.asyncio
async def test_copy_cross_region(client: AsyncClient, app_with_volumes: Application):
    # Setup: create schedule and take snapshots
    await client.post(
        "/api/v1/replication/schedules",
        json={"application_id": str(app_with_volumes.id)},
    )
    await client.post(
        "/api/v1/replication/snapshots",
        json={"application_id": str(app_with_volumes.id)},
    )

    resp = await client.post(
        f"/api/v1/replication/{app_with_volumes.id}/copy-cross-region"
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    for snap in data:
        assert snap["copied_to_region"] == "us-east"


@pytest.mark.asyncio
async def test_list_all_replication_status(
    client: AsyncClient, app_with_volumes: Application
):
    resp = await client.get("/api/v1/replication")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    assert data[0]["application_name"] == "Replication Test App"
