"""Tests for the MetricsCollector service — snapshot, storage, agent, and event metrics."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.alert import Alert
from app.models.application import Application
from app.models.dr_agent import DRAgent
from app.models.recovery import RecoveryEvent
from app.models.resource import Resource
from app.models.snapshot import Snapshot
from app.services.metrics_collector import MetricsCollector


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Metrics Account",
        ibm_cloud_account_id=f"test-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="enc",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def application(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="MetricsApp",
        tier="business",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.fixture
async def resource(
    db_session: AsyncSession, account: Account, application: Application
) -> Resource:
    res = Resource(
        crn=f"crn:v1:volume:{uuid.uuid4()}",
        name="metrics-volume",
        resource_type="volume",
        region="us-south",
        vpc_id="vpc-001",
        status="available",
        application_id=application.id,
        account_id=account.id,
    )
    db_session.add(res)
    await db_session.flush()
    return res


@pytest.fixture
def collector() -> MetricsCollector:
    return MetricsCollector()


# -- get_snapshot_metrics -----------------------------------------------------


@pytest.mark.asyncio
async def test_get_snapshot_metrics_empty(
    db_session: AsyncSession, account: Account, collector: MetricsCollector
):
    metrics = await collector.get_snapshot_metrics(account.id, db_session)
    assert metrics["total_snapshots"] == 0
    assert metrics["available"] == 0
    assert metrics["failed"] == 0
    assert metrics["pending"] == 0
    assert metrics["success_rate"] == 0.0


@pytest.mark.asyncio
async def test_get_snapshot_metrics_with_snapshots(
    db_session: AsyncSession,
    account: Account,
    resource: Resource,
    collector: MetricsCollector,
):
    now = datetime.now(UTC)

    snapshots = [
        Snapshot(
            resource_id=resource.id,
            snapshot_crn=f"crn:snap:{uuid.uuid4()}",
            status="available",
            region="us-south",
            size_gb=100,
            captured_at=now - timedelta(hours=2),
        ),
        Snapshot(
            resource_id=resource.id,
            snapshot_crn=f"crn:snap:{uuid.uuid4()}",
            status="available",
            region="us-south",
            size_gb=100,
            captured_at=now - timedelta(minutes=30),
        ),
        Snapshot(
            resource_id=resource.id,
            snapshot_crn=f"crn:snap:{uuid.uuid4()}",
            status="failed",
            region="us-south",
            size_gb=0,
            captured_at=now - timedelta(hours=1),
        ),
        Snapshot(
            resource_id=resource.id,
            snapshot_crn=f"crn:snap:{uuid.uuid4()}",
            status="pending",
            region="us-south",
            size_gb=0,
            captured_at=now,
        ),
    ]
    db_session.add_all(snapshots)
    await db_session.flush()

    metrics = await collector.get_snapshot_metrics(account.id, db_session)
    assert metrics["total_snapshots"] == 4
    assert metrics["available"] == 2
    assert metrics["failed"] == 1
    assert metrics["pending"] == 1
    assert metrics["last_24h"] == 4
    assert metrics["last_1h"] == 2  # 30min snap + pending
    assert metrics["success_rate"] == 50.0


# -- get_storage_metrics ------------------------------------------------------


@pytest.mark.asyncio
async def test_get_storage_metrics_empty(
    db_session: AsyncSession, account: Account, collector: MetricsCollector
):
    metrics = await collector.get_storage_metrics(account.id, db_session)
    assert metrics["total_storage_gb"] == 0
    assert metrics["growth_trend"] == "stable"


@pytest.mark.asyncio
async def test_get_storage_metrics_with_data(
    db_session: AsyncSession,
    account: Account,
    resource: Resource,
    collector: MetricsCollector,
):
    now = datetime.now(UTC)

    # Recent week: 200 GB
    snap1 = Snapshot(
        resource_id=resource.id,
        snapshot_crn=f"crn:snap:{uuid.uuid4()}",
        status="available",
        region="us-south",
        size_gb=200,
        captured_at=now - timedelta(days=1),
    )
    # Previous week: 100 GB
    snap2 = Snapshot(
        resource_id=resource.id,
        snapshot_crn=f"crn:snap:{uuid.uuid4()}",
        status="available",
        region="us-south",
        size_gb=100,
        captured_at=now - timedelta(days=10),
    )
    db_session.add_all([snap1, snap2])
    await db_session.flush()

    metrics = await collector.get_storage_metrics(account.id, db_session)
    assert metrics["total_storage_gb"] == 300
    assert metrics["recent_7d_gb"] == 200
    assert metrics["previous_7d_gb"] == 100
    assert metrics["growth_gb"] == 100
    assert metrics["growth_trend"] == "growing"


# -- get_agent_health ---------------------------------------------------------


@pytest.mark.asyncio
async def test_get_agent_health_empty(
    db_session: AsyncSession, account: Account, collector: MetricsCollector
):
    health = await collector.get_agent_health(account.id, db_session)
    assert health["total_agents"] == 0
    assert health["online"] == 0
    assert health["offline"] == 0
    assert health["avg_heartbeat_age_seconds"] is None


@pytest.mark.asyncio
async def test_get_agent_health_with_agents(
    db_session: AsyncSession, account: Account, collector: MetricsCollector
):
    now = datetime.now(UTC)

    online_agent = DRAgent(
        vsi_id="vsi-online",
        region="us-south",
        status="active",
        last_heartbeat=now - timedelta(seconds=30),  # Within 5 min
        capabilities_json="[]",
        account_id=account.id,
    )
    offline_agent = DRAgent(
        vsi_id="vsi-offline",
        region="us-east",
        status="active",
        last_heartbeat=now - timedelta(minutes=10),  # Beyond 5 min
        capabilities_json="[]",
        account_id=account.id,
    )
    no_hb_agent = DRAgent(
        vsi_id="vsi-nohb",
        region="eu-de",
        status="registering",
        last_heartbeat=None,
        capabilities_json="[]",
        account_id=account.id,
    )
    db_session.add_all([online_agent, offline_agent, no_hb_agent])
    await db_session.flush()

    health = await collector.get_agent_health(account.id, db_session)
    assert health["total_agents"] == 3
    assert health["online"] == 1
    assert health["offline"] == 2
    assert health["avg_heartbeat_age_seconds"] is not None
    assert len(health["agents"]) == 3


# -- get_event_timeline -------------------------------------------------------


@pytest.mark.asyncio
async def test_get_event_timeline_empty(
    db_session: AsyncSession, account: Account, collector: MetricsCollector
):
    events = await collector.get_event_timeline(account.id, db_session)
    assert events == []


@pytest.mark.asyncio
async def test_get_event_timeline_includes_recovery_events(
    db_session: AsyncSession,
    account: Account,
    application: Application,
    collector: MetricsCollector,
):
    event = RecoveryEvent(
        application_id=application.id,
        event_type="failover",
        status="completed",
        target_region="us-east",
    )
    db_session.add(event)
    await db_session.flush()

    events = await collector.get_event_timeline(account.id, db_session)
    assert len(events) >= 1
    assert any(e["event_type"] == "recovery" for e in events)
    assert any(e["subtype"] == "failover" for e in events)


@pytest.mark.asyncio
async def test_get_event_timeline_includes_alerts(
    db_session: AsyncSession,
    account: Account,
    application: Application,
    collector: MetricsCollector,
):
    alert = Alert(
        application_id=application.id,
        severity="critical",
        title="Snapshot Failed",
        message="Volume snapshot timed out",
        status="active",
    )
    db_session.add(alert)
    await db_session.flush()

    events = await collector.get_event_timeline(account.id, db_session)
    assert len(events) >= 1
    assert any(e["event_type"] == "alert" for e in events)
    assert any(e["title"] == "Snapshot Failed" for e in events)


@pytest.mark.asyncio
async def test_get_event_timeline_sorted_by_timestamp(
    db_session: AsyncSession,
    account: Account,
    application: Application,
    collector: MetricsCollector,
):
    event1 = RecoveryEvent(
        application_id=application.id,
        event_type="failover",
        status="completed",
        target_region="us-east",
    )
    alert1 = Alert(
        application_id=application.id,
        severity="warning",
        title="RPO Drift",
        message="RPO target at risk",
        status="active",
    )
    db_session.add_all([event1, alert1])
    await db_session.flush()

    events = await collector.get_event_timeline(account.id, db_session)
    assert len(events) >= 2
    # Events should be sorted by timestamp descending
    for i in range(len(events) - 1):
        ts_a = events[i]["timestamp"] or ""
        ts_b = events[i + 1]["timestamp"] or ""
        assert ts_a >= ts_b
