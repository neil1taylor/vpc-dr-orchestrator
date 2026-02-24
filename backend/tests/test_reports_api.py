import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application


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
async def app_essential(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="Essential App",
        tier="essential",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
        confidence_score=70,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.fixture
async def app_business(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="Business App",
        tier="business",
        source_region="us-south",
        target_region="eu-gb",
        account_id=account.id,
        confidence_score=85,
    )
    db_session.add(app)
    await db_session.flush()
    return app


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_no_apps(client: AsyncClient):
    resp = await client.get("/api/v1/reports/dashboard")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_applications"] == 0
    assert data["protected_applications"] == 0
    assert data["at_risk_applications"] == 0
    assert data["average_confidence"] == 0.0
    assert data["active_alerts"] == 0
    assert data["upcoming_tests"] == 0
    assert data["estimated_monthly_cost"] == 0.0


@pytest.mark.asyncio
async def test_dashboard_with_apps(
    client: AsyncClient, app_essential: Application, app_business: Application
):
    resp = await client.get("/api/v1/reports/dashboard")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_applications"] == 2
    # Average of 70 and 85
    assert data["average_confidence"] == 77.5
    assert data["protected_applications"] == 0
    assert data["at_risk_applications"] == 0


# ---------------------------------------------------------------------------
# Cost Summary
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_cost_summary_empty(client: AsyncClient):
    resp = await client.get("/api/v1/reports/cost-summary")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_monthly"] == 0.0
    assert data["application_costs"] == []
    assert data["currency"] == "USD"


@pytest.mark.asyncio
async def test_cost_summary_with_apps(
    client: AsyncClient, app_essential: Application
):
    resp = await client.get("/api/v1/reports/cost-summary")
    assert resp.status_code == 200
    data = resp.json()
    # Should return cost entries for the existing app
    assert isinstance(data["application_costs"], list)
    assert isinstance(data["total_monthly"], float)


# ---------------------------------------------------------------------------
# Compliance
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_compliance_returns_empty_list(client: AsyncClient):
    resp = await client.get("/api/v1/reports/compliance")
    assert resp.status_code == 200
    assert resp.json() == []


# ---------------------------------------------------------------------------
# Generate Reports
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_generate_executive_report(
    client: AsyncClient, account: Account
):
    resp = await client.post(
        "/api/v1/reports/generate/executive",
        json={"account_id": str(account.id)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["report_type"] == "executive"
    assert data["format"] == "json"
    assert data["account_id"] == str(account.id)
    assert "title" in data
    assert isinstance(data["content"], dict)
    assert "id" in data
    assert "generated_at" in data


@pytest.mark.asyncio
async def test_generate_compliance_report(
    client: AsyncClient, account: Account
):
    resp = await client.post(
        "/api/v1/reports/generate/compliance",
        json={"account_id": str(account.id)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["report_type"] == "compliance"
    assert data["format"] == "json"
    assert data["account_id"] == str(account.id)
    assert isinstance(data["content"], dict)


@pytest.mark.asyncio
async def test_generate_cost_report(
    client: AsyncClient, account: Account
):
    resp = await client.post(
        "/api/v1/reports/generate/cost",
        json={"account_id": str(account.id)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["report_type"] == "cost"
    assert data["format"] == "json"
    assert data["account_id"] == str(account.id)
    assert isinstance(data["content"], dict)


# ---------------------------------------------------------------------------
# List / Get Generated Reports
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_generated_reports_empty(
    client: AsyncClient, account: Account
):
    resp = await client.get(
        "/api/v1/reports/generated",
        params={"account_id": str(account.id)},
    )
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_list_generated_reports_with_data(
    client: AsyncClient, account: Account
):
    # Generate a report first
    await client.post(
        "/api/v1/reports/generate/executive",
        json={"account_id": str(account.id)},
    )

    resp = await client.get(
        "/api/v1/reports/generated",
        params={"account_id": str(account.id)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 1
    assert data[0]["report_type"] == "executive"
    assert "id" in data[0]
    assert "title" in data[0]
    assert "generated_at" in data[0]


@pytest.mark.asyncio
async def test_get_generated_report_found(
    client: AsyncClient, account: Account
):
    # Generate a report first
    gen_resp = await client.post(
        "/api/v1/reports/generate/executive",
        json={"account_id": str(account.id)},
    )
    report_id = gen_resp.json()["id"]

    resp = await client.get(f"/api/v1/reports/generated/{report_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == report_id
    assert data["report_type"] == "executive"
    assert data["account_id"] == str(account.id)
    assert isinstance(data["content"], dict)


@pytest.mark.asyncio
async def test_get_generated_report_not_found(client: AsyncClient):
    fake_id = str(uuid.uuid4())
    resp = await client.get(f"/api/v1/reports/generated/{fake_id}")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Metrics — Snapshots
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_snapshot_metrics(client: AsyncClient, account: Account):
    resp = await client.get(
        "/api/v1/reports/metrics/snapshots",
        params={"account_id": str(account.id)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_snapshots"] == 0
    assert data["available"] == 0
    assert data["failed"] == 0
    assert data["pending"] == 0
    assert data["last_24h"] == 0
    assert data["last_1h"] == 0
    assert data["success_rate"] == 0.0


# ---------------------------------------------------------------------------
# Metrics — Storage
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_storage_metrics(client: AsyncClient, account: Account):
    resp = await client.get(
        "/api/v1/reports/metrics/storage",
        params={"account_id": str(account.id)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_storage_gb"] == 0
    assert data["recent_7d_gb"] == 0
    assert data["previous_7d_gb"] == 0
    assert data["growth_gb"] == 0
    assert data["growth_trend"] == "stable"


# ---------------------------------------------------------------------------
# Metrics — Agent Health
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_agent_health_metrics(client: AsyncClient, account: Account):
    resp = await client.get(
        "/api/v1/reports/metrics/agents",
        params={"account_id": str(account.id)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_agents"] == 0
    assert data["online"] == 0
    assert data["offline"] == 0
    assert data["avg_heartbeat_age_seconds"] is None
    assert data["agents"] == []


# ---------------------------------------------------------------------------
# Anomalies
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_anomalies_list_empty(client: AsyncClient):
    resp = await client.get("/api/v1/reports/anomalies")
    assert resp.status_code == 200
    data = resp.json()
    assert data["items"] == []
    assert data["total"] == 0


@pytest.mark.asyncio
async def test_anomaly_detection(client: AsyncClient):
    resp = await client.post("/api/v1/reports/anomalies/detect")
    assert resp.status_code == 200
    data = resp.json()
    assert "anomalies_detected" in data
    assert isinstance(data["anomalies_detected"], int)


@pytest.mark.asyncio
async def test_baseline_update(client: AsyncClient):
    resp = await client.post("/api/v1/reports/anomalies/update-baselines")
    assert resp.status_code == 200
    data = resp.json()
    assert "updated" in data
    assert "created" in data
    assert isinstance(data["updated"], int)
    assert isinstance(data["created"], int)
