import uuid
from datetime import UTC, datetime

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application
from app.models.replication_schedule import ReplicationSchedule


@pytest.mark.asyncio
async def test_empty_dashboard(client: AsyncClient):
    resp = await client.get("/api/v1/reports/dashboard")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_applications"] >= 0
    assert data["average_confidence"] >= 0
    assert data["upcoming_tests"] == 0
    assert "at_risk_applications" in data


@pytest.mark.asyncio
async def test_dashboard_with_data(client: AsyncClient, db_session: AsyncSession):
    acct = Account(
        name="Dashboard Test",
        ibm_cloud_account_id=f"dash-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="enc",
    )
    db_session.add(acct)
    await db_session.flush()

    apps = []
    for name, tier, score in [
        ("App1", "essential", 80),
        ("App2", "business", 60),
        ("App3", "critical", 0),
    ]:
        app = Application(
            name=name,
            tier=tier,
            source_region="us-south",
            target_region="us-east",
            account_id=acct.id,
            confidence_score=score,
        )
        db_session.add(app)
        apps.append(app)
    await db_session.flush()

    # Create replication schedules with snapshots for 2 apps (makes them "protected")
    for app in apps[:2]:
        sched = ReplicationSchedule(
            application_id=app.id,
            status="active",
            rpo_target_hours=24.0,
            snapshot_interval_hours=24.0,
            last_snapshot_at=datetime.now(UTC),
            target_region="us-east",
        )
        db_session.add(sched)
    await db_session.flush()

    resp = await client.get("/api/v1/reports/dashboard")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_applications"] >= 3
    assert data["protected_applications"] >= 2
    assert data["average_confidence"] > 0
    assert data["at_risk_applications"] >= 0
