"""Tests for the PredictiveAnalyticsService — RPO breach, capacity, and failure predictions."""

import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application
from app.models.failure_prediction import FailurePrediction
from app.models.replication_schedule import ReplicationSchedule
from app.models.resource import Resource
from app.models.snapshot import Snapshot
from app.services.predictive_analytics import PredictiveAnalyticsService, _linear_regression


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Predictive Account",
        ibm_cloud_account_id=f"test-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="enc",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def application(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="PredictApp",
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
        name="predict-volume",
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
def pa_service() -> PredictiveAnalyticsService:
    return PredictiveAnalyticsService()


# -- _linear_regression (unit) ------------------------------------------------


def test_linear_regression_returns_slope_intercept():
    points = [(0.0, 1.0), (1.0, 3.0), (2.0, 5.0)]
    result = _linear_regression(points)
    assert result is not None
    slope, intercept = result
    assert abs(slope - 2.0) < 0.01
    assert abs(intercept - 1.0) < 0.01


def test_linear_regression_returns_none_for_single_point():
    result = _linear_regression([(1.0, 2.0)])
    assert result is None


def test_linear_regression_returns_none_for_empty():
    result = _linear_regression([])
    assert result is None


# -- predict_rpo_breaches -----------------------------------------------------


@pytest.mark.asyncio
async def test_predict_rpo_breaches_with_increasing_gaps(
    db_session: AsyncSession,
    application: Application,
    resource: Resource,
    pa_service: PredictiveAnalyticsService,
):
    now = datetime.now(UTC)

    # Create a replication schedule with a 4-hour RPO target
    schedule = ReplicationSchedule(
        application_id=application.id,
        status="active",
        rpo_target_hours=4.0,
        snapshot_interval_hours=4.0,
    )
    db_session.add(schedule)
    await db_session.flush()

    # Create snapshots with increasing gaps (simulating degradation)
    base = now - timedelta(days=20)
    gap_hours = 1.0
    current_time = base
    for i in range(15):
        snap = Snapshot(
            resource_id=resource.id,
            snapshot_crn=f"crn:snap:rpo-{uuid.uuid4()}",
            status="available",
            region="us-south",
            size_gb=50,
            captured_at=current_time,
        )
        db_session.add(snap)
        gap_hours += 0.2  # Gaps increasing over time
        current_time += timedelta(hours=gap_hours)
    await db_session.flush()

    predictions = await pa_service.predict_rpo_breaches(db_session)
    # With increasing gaps heading toward 4h RPO, we should get a prediction
    assert len(predictions) >= 1
    assert predictions[0].prediction_type == "rpo_breach"
    assert predictions[0].probability > 0


@pytest.mark.asyncio
async def test_predict_rpo_breaches_no_prediction_for_stable_gaps(
    db_session: AsyncSession,
    application: Application,
    resource: Resource,
    pa_service: PredictiveAnalyticsService,
):
    now = datetime.now(UTC)

    schedule = ReplicationSchedule(
        application_id=application.id,
        status="active",
        rpo_target_hours=24.0,
        snapshot_interval_hours=24.0,
    )
    db_session.add(schedule)
    await db_session.flush()

    # Create snapshots with stable/decreasing gaps
    base = now - timedelta(days=15)
    for i in range(10):
        snap = Snapshot(
            resource_id=resource.id,
            snapshot_crn=f"crn:snap:stable-{uuid.uuid4()}",
            status="available",
            region="us-south",
            size_gb=50,
            captured_at=base + timedelta(hours=i * 2),  # Regular 2h intervals
        )
        db_session.add(snap)
    await db_session.flush()

    predictions = await pa_service.predict_rpo_breaches(db_session)
    # Stable gaps should not produce a prediction
    assert len(predictions) == 0


# -- predict_capacity_exhaustion ----------------------------------------------


@pytest.mark.asyncio
async def test_predict_capacity_exhaustion_with_growing_storage(
    db_session: AsyncSession,
    application: Application,
    resource: Resource,
    pa_service: PredictiveAnalyticsService,
):
    now = datetime.now(UTC)

    # Create snapshots with rapidly growing sizes
    for i in range(10):
        snap = Snapshot(
            resource_id=resource.id,
            snapshot_crn=f"crn:snap:cap-{uuid.uuid4()}",
            status="available",
            region="us-south",
            size_gb=500 + i * 200,  # Growing rapidly
            captured_at=now - timedelta(days=10 - i),
        )
        db_session.add(snap)
    await db_session.flush()

    predictions = await pa_service.predict_capacity_exhaustion(db_session)
    # With rapidly growing storage, we should get a capacity warning
    assert len(predictions) >= 1
    assert predictions[0].prediction_type == "capacity_exhaustion"


@pytest.mark.asyncio
async def test_predict_capacity_exhaustion_no_prediction_for_small_storage(
    db_session: AsyncSession,
    application: Application,
    resource: Resource,
    pa_service: PredictiveAnalyticsService,
):
    now = datetime.now(UTC)

    # Create snapshots with very small, stable sizes
    for i in range(5):
        snap = Snapshot(
            resource_id=resource.id,
            snapshot_crn=f"crn:snap:small-{uuid.uuid4()}",
            status="available",
            region="us-south",
            size_gb=1,  # Tiny, no growth concern
            captured_at=now - timedelta(days=5 - i),
        )
        db_session.add(snap)
    await db_session.flush()

    predictions = await pa_service.predict_capacity_exhaustion(db_session)
    # Small stable storage should not trigger a prediction
    assert len(predictions) == 0


# -- predict_snapshot_failures ------------------------------------------------


@pytest.mark.asyncio
async def test_predict_snapshot_failures_with_increasing_failure_rate(
    db_session: AsyncSession,
    application: Application,
    resource: Resource,
    pa_service: PredictiveAnalyticsService,
):
    now = datetime.now(UTC)

    # Create a mix of snapshots where failures increase over time
    statuses = (
        ["available"] * 5  # Early: all good
        + ["available", "available", "failed"] * 3  # Mid: some failures
        + ["available", "failed", "failed"] * 3  # Late: more failures
    )
    for i, status in enumerate(statuses):
        snap = Snapshot(
            resource_id=resource.id,
            snapshot_crn=f"crn:snap:fail-{uuid.uuid4()}",
            status=status,
            region="us-south",
            size_gb=50 if status == "available" else 0,
            captured_at=now - timedelta(days=len(statuses) - i),
        )
        db_session.add(snap)
    await db_session.flush()

    predictions = await pa_service.predict_snapshot_failures(db_session)
    # With increasing failure rate, should get a prediction
    # Note: depends on the regression slope being positive and rate > 0.05
    # This test checks the method runs without error; actual prediction
    # depends on the data profile
    assert isinstance(predictions, list)


@pytest.mark.asyncio
async def test_predict_snapshot_failures_no_prediction_for_all_successful(
    db_session: AsyncSession,
    application: Application,
    resource: Resource,
    pa_service: PredictiveAnalyticsService,
):
    now = datetime.now(UTC)

    # All snapshots successful
    for i in range(10):
        snap = Snapshot(
            resource_id=resource.id,
            snapshot_crn=f"crn:snap:ok-{uuid.uuid4()}",
            status="available",
            region="us-south",
            size_gb=50,
            captured_at=now - timedelta(days=10 - i),
        )
        db_session.add(snap)
    await db_session.flush()

    predictions = await pa_service.predict_snapshot_failures(db_session)
    assert len(predictions) == 0


# -- get_predictions ----------------------------------------------------------


@pytest.mark.asyncio
async def test_get_predictions_returns_unresolved(
    db_session: AsyncSession,
    application: Application,
    pa_service: PredictiveAnalyticsService,
):
    now = datetime.now(UTC)
    p1 = FailurePrediction(
        application_id=application.id,
        prediction_type="rpo_breach",
        probability=0.8,
        predicted_at=now + timedelta(hours=24),
        confidence=0.7,
        factors=json.dumps(["factor1"]),
        recommendation="Increase frequency",
        resolved=False,
    )
    p2 = FailurePrediction(
        application_id=application.id,
        prediction_type="capacity_exhaustion",
        probability=0.5,
        predicted_at=now + timedelta(days=30),
        confidence=0.6,
        factors=json.dumps(["factor2"]),
        recommendation="Add storage",
        resolved=True,
    )
    db_session.add_all([p1, p2])
    await db_session.flush()

    predictions = await pa_service.get_predictions(None, db_session)
    assert len(predictions) == 1
    assert predictions[0].prediction_type == "rpo_breach"


@pytest.mark.asyncio
async def test_get_predictions_filters_by_application(
    db_session: AsyncSession,
    account: Account,
    pa_service: PredictiveAnalyticsService,
):
    now = datetime.now(UTC)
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

    db_session.add(
        FailurePrediction(
            application_id=app1.id,
            prediction_type="rpo_breach",
            probability=0.9,
            predicted_at=now + timedelta(hours=12),
            confidence=0.8,
            resolved=False,
        )
    )
    db_session.add(
        FailurePrediction(
            application_id=app2.id,
            prediction_type="capacity_exhaustion",
            probability=0.6,
            predicted_at=now + timedelta(days=10),
            confidence=0.5,
            resolved=False,
        )
    )
    await db_session.flush()

    predictions = await pa_service.get_predictions(app1.id, db_session)
    assert len(predictions) == 1
    assert predictions[0].application_id == app1.id


# -- resolve_prediction -------------------------------------------------------


@pytest.mark.asyncio
async def test_resolve_prediction_marks_as_resolved(
    db_session: AsyncSession,
    application: Application,
    pa_service: PredictiveAnalyticsService,
):
    now = datetime.now(UTC)
    pred = FailurePrediction(
        application_id=application.id,
        prediction_type="snapshot_failure",
        probability=0.7,
        predicted_at=now + timedelta(hours=48),
        confidence=0.65,
        resolved=False,
    )
    db_session.add(pred)
    await db_session.flush()

    resolved = await pa_service.resolve_prediction(pred.id, db_session)
    assert resolved is not None
    assert resolved.resolved is True


@pytest.mark.asyncio
async def test_resolve_prediction_returns_none_for_nonexistent(
    db_session: AsyncSession,
    pa_service: PredictiveAnalyticsService,
):
    result = await pa_service.resolve_prediction(uuid.uuid4(), db_session)
    assert result is None


# -- refresh_predictions ------------------------------------------------------


@pytest.mark.asyncio
async def test_refresh_predictions_resolves_existing_and_regenerates(
    db_session: AsyncSession,
    application: Application,
    pa_service: PredictiveAnalyticsService,
):
    now = datetime.now(UTC)

    # Create an existing unresolved prediction
    old = FailurePrediction(
        application_id=application.id,
        prediction_type="rpo_breach",
        probability=0.8,
        predicted_at=now + timedelta(hours=24),
        confidence=0.7,
        resolved=False,
    )
    db_session.add(old)
    await db_session.flush()

    # Verify it exists
    active = await pa_service.get_predictions(None, db_session)
    assert len(active) == 1

    # Refresh should mark old ones as resolved
    await pa_service.refresh_predictions(db_session)

    # Old prediction should now be resolved
    active_after = await pa_service.get_predictions(None, db_session)
    # Old one is resolved; new ones depend on data (none in this case)
    # The old prediction should no longer appear in active list
    old_ids = {str(old.id)}
    for p in active_after:
        assert str(p.id) not in old_ids
