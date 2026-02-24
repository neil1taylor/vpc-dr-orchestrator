import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.alert import Alert
from app.models.application import Application
from app.models.user import User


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
async def test_app(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="Alert Test App",
        tier="essential",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.fixture
async def test_user(db_session: AsyncSession, account: Account) -> User:
    user = User(
        email="test@example.com",
        name="Test User",
        role="admin",
        account_id=account.id,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture
async def sample_alerts(
    db_session: AsyncSession, test_app: Application
) -> list[Alert]:
    alerts = []
    for sev, title in [
        ("critical", "RPO violation"),
        ("warning", "RPO at risk"),
        ("info", "Snapshot completed"),
    ]:
        alert = Alert(
            application_id=test_app.id,
            severity=sev,
            title=title,
            message=f"Test {sev} alert",
            status="active",
        )
        db_session.add(alert)
        alerts.append(alert)
    await db_session.flush()
    return alerts


@pytest.mark.asyncio
async def test_list_alerts(client: AsyncClient, sample_alerts: list[Alert]):
    resp = await client.get("/api/v1/alerts")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 3


@pytest.mark.asyncio
async def test_list_alerts_filter_severity(
    client: AsyncClient, sample_alerts: list[Alert]
):
    resp = await client.get("/api/v1/alerts", params={"severity": "critical"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["severity"] == "critical"


@pytest.mark.asyncio
async def test_list_alerts_filter_status(
    client: AsyncClient, sample_alerts: list[Alert]
):
    resp = await client.get("/api/v1/alerts", params={"status": "active"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 3


@pytest.mark.asyncio
async def test_acknowledge_alert(
    client: AsyncClient, sample_alerts: list[Alert], test_user: User
):
    alert_id = str(sample_alerts[0].id)
    resp = await client.post(
        f"/api/v1/alerts/{alert_id}/acknowledge",
        json={"user_id": str(test_user.id)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "acknowledged"


@pytest.mark.asyncio
async def test_resolve_alert(client: AsyncClient, sample_alerts: list[Alert]):
    alert_id = str(sample_alerts[0].id)
    resp = await client.post(f"/api/v1/alerts/{alert_id}/resolve")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "resolved"


@pytest.mark.asyncio
async def test_acknowledge_not_found(client: AsyncClient):
    fake_id = str(uuid.uuid4())
    resp = await client.post(
        f"/api/v1/alerts/{fake_id}/acknowledge",
        json={"user_id": str(uuid.uuid4())},
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_rpo_compliance_check(
    client: AsyncClient, test_app: Application
):
    # App has no schedule → should get warning alert
    resp = await client.post("/api/v1/alerts/check-rpo")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 1
    assert any(
        a["severity"] == "warning" and "no replication schedule" in a["title"].lower()
        for a in data
    )
