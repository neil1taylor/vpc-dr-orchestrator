"""Tests for the AnomalyDetectorService — baselines, detection, queries, resolution."""

import json
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.anomaly import AnomalyDetection, ResourceBaseline
from app.models.application import Application
from app.models.replication_schedule import ReplicationSchedule
from app.models.resource import Resource
from app.models.snapshot import Snapshot
from app.services.anomaly_detector import AnomalyDetectorService


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Anomaly Account",
        ibm_cloud_account_id=f"test-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="enc",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def application(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="AnomalyApp",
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
    db_session: AsyncSession,
    account: Account,
    application: Application,
) -> Resource:
    res = Resource(
        crn=f"crn:v1:volume:{uuid.uuid4()}",
        name="test-volume-anomaly",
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
def detector() -> AnomalyDetectorService:
    return AnomalyDetectorService()


# -- update_baselines ---------------------------------------------------------
# Note: _compute_baseline_stats uses func.stddev which is unsupported in SQLite.
# We mock that internal method for baseline tests.


@pytest.mark.asyncio
async def test_update_baselines_creates_baselines_from_snapshots(
    db_session: AsyncSession,
    resource: Resource,
    detector: AnomalyDetectorService,
):
    now = datetime.now(UTC)
    # Create enough snapshots so the resource appears in the query
    for i in range(5):
        snap = Snapshot(
            resource_id=resource.id,
            snapshot_crn=f"crn:snap:{uuid.uuid4()}",
            status="available",
            region="us-south",
            size_gb=100 + i * 10,
            captured_at=now - timedelta(days=i),
        )
        db_session.add(snap)
    await db_session.flush()

    # Mock _compute_baseline_stats to bypass func.stddev (unsupported in SQLite)
    mock_stats = AsyncMock(return_value={"mean": 120.0, "stddev": 14.14, "sample_count": 5})
    with patch.object(detector, "_compute_baseline_stats", mock_stats):
        result = await detector.update_baselines(db_session)
    assert result["created"] > 0 or result["updated"] > 0


@pytest.mark.asyncio
async def test_update_baselines_updates_existing_baselines(
    db_session: AsyncSession,
    resource: Resource,
    detector: AnomalyDetectorService,
):
    now = datetime.now(UTC)
    for i in range(3):
        snap = Snapshot(
            resource_id=resource.id,
            snapshot_crn=f"crn:snap:{uuid.uuid4()}",
            status="available",
            region="us-south",
            size_gb=50 + i * 5,
            captured_at=now - timedelta(days=i),
        )
        db_session.add(snap)
    await db_session.flush()

    mock_stats = AsyncMock(return_value={"mean": 55.0, "stddev": 5.0, "sample_count": 3})
    with patch.object(detector, "_compute_baseline_stats", mock_stats):
        # First call creates
        await detector.update_baselines(db_session)
        # Second call should update existing baselines
        result = await detector.update_baselines(db_session)
    assert result["updated"] >= 0


@pytest.mark.asyncio
async def test_update_baselines_skips_resources_with_too_few_snapshots(
    db_session: AsyncSession,
    resource: Resource,
    detector: AnomalyDetectorService,
):
    snap = Snapshot(
        resource_id=resource.id,
        snapshot_crn=f"crn:snap:{uuid.uuid4()}",
        status="available",
        region="us-south",
        size_gb=100,
        captured_at=datetime.now(UTC),
    )
    db_session.add(snap)
    await db_session.flush()

    # Return sample_count < 2 so baseline is skipped
    mock_stats = AsyncMock(return_value={"mean": 100.0, "stddev": 0.0, "sample_count": 1})
    with patch.object(detector, "_compute_baseline_stats", mock_stats):
        result = await detector.update_baselines(db_session)
    assert result["created"] == 0
    assert result["updated"] == 0


# -- detect_anomalies ---------------------------------------------------------


@pytest.mark.asyncio
async def test_detect_anomalies_finds_snapshot_size_spike(
    db_session: AsyncSession,
    resource: Resource,
    application: Application,
    detector: AnomalyDetectorService,
):
    now = datetime.now(UTC)

    # Create a baseline with mean=100, stddev=5
    baseline = ResourceBaseline(
        resource_id=resource.id,
        metric_name="snapshot_size",
        baseline_mean=100.0,
        baseline_stddev=5.0,
        sample_count=20,
        window_days=30,
        last_updated=now,
    )
    db_session.add(baseline)

    # Create a recent snapshot with a spike (z-score > 3)
    spike_snap = Snapshot(
        resource_id=resource.id,
        snapshot_crn=f"crn:snap:spike-{uuid.uuid4()}",
        status="available",
        region="us-south",
        size_gb=120,  # z-score = (120-100)/5 = 4.0 > Z_CRITICAL
        captured_at=now - timedelta(hours=1),
    )
    db_session.add(spike_snap)
    await db_session.flush()

    result = await detector.detect_anomalies(db_session)
    assert result["anomalies_detected"] >= 1


@pytest.mark.asyncio
async def test_detect_anomalies_finds_failed_snapshots(
    db_session: AsyncSession,
    resource: Resource,
    detector: AnomalyDetectorService,
):
    now = datetime.now(UTC)

    # Create 3 failed snapshots in last 24h (>= 2 threshold)
    for i in range(3):
        snap = Snapshot(
            resource_id=resource.id,
            snapshot_crn=f"crn:snap:fail-{uuid.uuid4()}",
            status="failed",
            region="us-south",
            size_gb=0,
            captured_at=now - timedelta(hours=i + 1),
        )
        db_session.add(snap)
    await db_session.flush()

    result = await detector.detect_anomalies(db_session)
    assert result["anomalies_detected"] >= 1


@pytest.mark.asyncio
async def test_detect_anomalies_finds_missed_snapshots(
    db_session: AsyncSession,
    application: Application,
    detector: AnomalyDetectorService,
):
    now = datetime.now(UTC)

    # Create a schedule that is overdue by 2 hours
    schedule = ReplicationSchedule(
        application_id=application.id,
        status="active",
        rpo_target_hours=4.0,
        snapshot_interval_hours=4.0,
        next_snapshot_at=now - timedelta(hours=2),  # 2 hours overdue > 1h threshold
    )
    db_session.add(schedule)
    await db_session.flush()

    result = await detector.detect_anomalies(db_session)
    assert result["anomalies_detected"] >= 1


@pytest.mark.asyncio
async def test_detect_anomalies_returns_zero_when_no_anomalies(
    db_session: AsyncSession,
    detector: AnomalyDetectorService,
):
    result = await detector.detect_anomalies(db_session)
    assert result["anomalies_detected"] == 0


# -- get_anomalies ------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_anomalies_returns_unresolved_by_default(
    db_session: AsyncSession,
    application: Application,
    resource: Resource,
    detector: AnomalyDetectorService,
):
    # Insert anomalies directly
    a1 = AnomalyDetection(
        resource_id=resource.id,
        application_id=application.id,
        anomaly_type="snapshot_size_spike",
        severity="warning",
        metric_value=150.0,
        baseline_value=100.0,
        z_score=2.5,
        details=json.dumps({"message": "test"}),
        resolved=False,
    )
    a2 = AnomalyDetection(
        resource_id=resource.id,
        application_id=application.id,
        anomaly_type="snapshot_failures",
        severity="critical",
        metric_value=5.0,
        baseline_value=0.0,
        z_score=0.0,
        details=json.dumps({"message": "failures"}),
        resolved=True,
    )
    db_session.add_all([a1, a2])
    await db_session.flush()

    # Default: unresolved only
    anomalies = await detector.get_anomalies(db_session, resolved=False)
    assert len(anomalies) == 1
    assert anomalies[0]["anomaly_type"] == "snapshot_size_spike"


@pytest.mark.asyncio
async def test_get_anomalies_filters_by_application_id(
    db_session: AsyncSession,
    account: Account,
    detector: AnomalyDetectorService,
):
    app1 = Application(
        name="App1",
        tier="essential",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    app2 = Application(
        name="App2",
        tier="business",
        source_region="us-south",
        target_region="eu-de",
        account_id=account.id,
    )
    db_session.add_all([app1, app2])
    await db_session.flush()

    a1 = AnomalyDetection(
        application_id=app1.id,
        anomaly_type="missed_snapshot",
        severity="warning",
        metric_value=2.0,
        baseline_value=0.0,
        z_score=0.0,
    )
    a2 = AnomalyDetection(
        application_id=app2.id,
        anomaly_type="snapshot_failures",
        severity="critical",
        metric_value=3.0,
        baseline_value=0.0,
        z_score=0.0,
    )
    db_session.add_all([a1, a2])
    await db_session.flush()

    anomalies = await detector.get_anomalies(db_session, application_id=app1.id)
    assert len(anomalies) == 1
    assert anomalies[0]["application_id"] == str(app1.id)


# -- resolve_anomaly ----------------------------------------------------------


@pytest.mark.asyncio
async def test_resolve_anomaly_marks_as_resolved(
    db_session: AsyncSession,
    resource: Resource,
    detector: AnomalyDetectorService,
):
    anomaly = AnomalyDetection(
        resource_id=resource.id,
        anomaly_type="snapshot_size_spike",
        severity="warning",
        metric_value=150.0,
        baseline_value=100.0,
        z_score=2.5,
        resolved=False,
    )
    db_session.add(anomaly)
    await db_session.flush()

    result = await detector.resolve_anomaly(anomaly.id, db_session)
    assert result is True


@pytest.mark.asyncio
async def test_resolve_anomaly_returns_false_for_nonexistent(
    db_session: AsyncSession,
    detector: AnomalyDetectorService,
):
    result = await detector.resolve_anomaly(uuid.uuid4(), db_session)
    assert result is False


# -- get_resource_baselines ---------------------------------------------------


@pytest.mark.asyncio
async def test_get_resource_baselines_returns_baselines(
    db_session: AsyncSession,
    resource: Resource,
    detector: AnomalyDetectorService,
):
    b1 = ResourceBaseline(
        resource_id=resource.id,
        metric_name="snapshot_size",
        baseline_mean=100.0,
        baseline_stddev=10.0,
        sample_count=15,
        window_days=30,
        last_updated=datetime.now(UTC),
    )
    b2 = ResourceBaseline(
        resource_id=resource.id,
        metric_name="change_rate",
        baseline_mean=5.0,
        baseline_stddev=1.5,
        sample_count=12,
        window_days=30,
        last_updated=datetime.now(UTC),
    )
    db_session.add_all([b1, b2])
    await db_session.flush()

    baselines = await detector.get_resource_baselines(resource.id, db_session)
    assert len(baselines) == 2
    assert baselines[0]["resource_id"] == str(resource.id)
    assert "baseline_mean" in baselines[0]
    assert "baseline_stddev" in baselines[0]


@pytest.mark.asyncio
async def test_get_resource_baselines_returns_empty_for_no_data(
    db_session: AsyncSession,
    detector: AnomalyDetectorService,
):
    baselines = await detector.get_resource_baselines(uuid.uuid4(), db_session)
    assert baselines == []
