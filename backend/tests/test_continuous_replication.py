"""Tests for the ContinuousReplicationService — lifecycle and lag monitoring."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application
from app.services.continuous_replication import ContinuousReplicationService


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="CR Account",
        ibm_cloud_account_id=f"test-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="enc",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def application(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="ContinuousApp",
        tier="always_on",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.fixture
def cr_service() -> ContinuousReplicationService:
    return ContinuousReplicationService()


# -- setup_replication --------------------------------------------------------


@pytest.mark.asyncio
async def test_setup_replication_creates_with_initializing_status(
    db_session: AsyncSession, application: Application, cr_service: ContinuousReplicationService
):
    replication = await cr_service.setup_replication(
        app_id=application.id,
        replication_type="db_streaming",
        source_config='{"host": "10.0.0.1"}',
        target_config='{"host": "10.1.0.1"}',
        db=db_session,
    )
    assert replication.status == "initializing"
    assert replication.replication_type == "db_streaming"
    assert replication.application_id == application.id


@pytest.mark.asyncio
async def test_setup_replication_raises_for_invalid_type(
    db_session: AsyncSession, application: Application, cr_service: ContinuousReplicationService
):
    with pytest.raises(ValueError, match="Invalid replication_type"):
        await cr_service.setup_replication(
            app_id=application.id,
            replication_type="invalid_type",
            source_config="{}",
            target_config="{}",
            db=db_session,
        )


# -- start_replication --------------------------------------------------------


@pytest.mark.asyncio
async def test_start_replication_transitions_initializing_to_active(
    db_session: AsyncSession, application: Application, cr_service: ContinuousReplicationService
):
    replication = await cr_service.setup_replication(
        app_id=application.id,
        replication_type="file_sync",
        source_config="{}",
        target_config="{}",
        db=db_session,
    )
    started = await cr_service.start_replication(replication.id, db_session)
    assert started.status == "active"
    assert started.lag_seconds == 0.0
    assert started.lag_bytes == 0


@pytest.mark.asyncio
async def test_start_replication_transitions_stopped_to_active(
    db_session: AsyncSession, application: Application, cr_service: ContinuousReplicationService
):
    replication = await cr_service.setup_replication(
        app_id=application.id,
        replication_type="block_mirror",
        source_config="{}",
        target_config="{}",
        db=db_session,
    )
    await cr_service.start_replication(replication.id, db_session)
    await cr_service.stop_replication(replication.id, db_session)

    restarted = await cr_service.start_replication(replication.id, db_session)
    assert restarted.status == "active"


@pytest.mark.asyncio
async def test_start_replication_raises_if_already_active(
    db_session: AsyncSession, application: Application, cr_service: ContinuousReplicationService
):
    replication = await cr_service.setup_replication(
        app_id=application.id,
        replication_type="db_streaming",
        source_config="{}",
        target_config="{}",
        db=db_session,
    )
    await cr_service.start_replication(replication.id, db_session)

    with pytest.raises(ValueError, match="Cannot start"):
        await cr_service.start_replication(replication.id, db_session)


# -- stop_replication ---------------------------------------------------------


@pytest.mark.asyncio
async def test_stop_replication_transitions_active_to_stopped(
    db_session: AsyncSession, application: Application, cr_service: ContinuousReplicationService
):
    replication = await cr_service.setup_replication(
        app_id=application.id,
        replication_type="file_sync",
        source_config="{}",
        target_config="{}",
        db=db_session,
    )
    await cr_service.start_replication(replication.id, db_session)
    stopped = await cr_service.stop_replication(replication.id, db_session)
    assert stopped.status == "stopped"


@pytest.mark.asyncio
async def test_stop_replication_raises_if_already_stopped(
    db_session: AsyncSession, application: Application, cr_service: ContinuousReplicationService
):
    replication = await cr_service.setup_replication(
        app_id=application.id,
        replication_type="db_streaming",
        source_config="{}",
        target_config="{}",
        db=db_session,
    )
    await cr_service.start_replication(replication.id, db_session)
    await cr_service.stop_replication(replication.id, db_session)

    with pytest.raises(ValueError, match="already stopped"):
        await cr_service.stop_replication(replication.id, db_session)


# -- get_lag ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_lag_returns_metrics_dict(
    db_session: AsyncSession, application: Application, cr_service: ContinuousReplicationService
):
    replication = await cr_service.setup_replication(
        app_id=application.id,
        replication_type="db_streaming",
        source_config="{}",
        target_config="{}",
        db=db_session,
    )
    await cr_service.start_replication(replication.id, db_session)

    lag = await cr_service.get_lag(replication.id, db_session)
    assert lag["replication_id"] == str(replication.id)
    assert lag["status"] == "active"
    assert lag["lag_seconds"] == 0.0
    assert "updated_at" in lag


# -- update_lag ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_update_lag_transitions_active_to_lagging_on_high_seconds(
    db_session: AsyncSession, application: Application, cr_service: ContinuousReplicationService
):
    replication = await cr_service.setup_replication(
        app_id=application.id,
        replication_type="db_streaming",
        source_config="{}",
        target_config="{}",
        db=db_session,
    )
    await cr_service.start_replication(replication.id, db_session)

    updated = await cr_service.update_lag(
        replication.id,
        lag_seconds=120.0,
        lag_bytes=0,
        db=db_session,
    )
    assert updated.status == "lagging"
    assert updated.lag_seconds == 120.0


@pytest.mark.asyncio
async def test_update_lag_transitions_active_to_lagging_on_high_bytes(
    db_session: AsyncSession, application: Application, cr_service: ContinuousReplicationService
):
    replication = await cr_service.setup_replication(
        app_id=application.id,
        replication_type="block_mirror",
        source_config="{}",
        target_config="{}",
        db=db_session,
    )
    await cr_service.start_replication(replication.id, db_session)

    big_bytes = 200 * 1024 * 1024  # 200 MB > 100 MB threshold
    updated = await cr_service.update_lag(
        replication.id,
        lag_seconds=10.0,
        lag_bytes=big_bytes,
        db=db_session,
    )
    assert updated.status == "lagging"


@pytest.mark.asyncio
async def test_update_lag_transitions_lagging_back_to_active(
    db_session: AsyncSession, application: Application, cr_service: ContinuousReplicationService
):
    replication = await cr_service.setup_replication(
        app_id=application.id,
        replication_type="db_streaming",
        source_config="{}",
        target_config="{}",
        db=db_session,
    )
    await cr_service.start_replication(replication.id, db_session)

    # Push to lagging
    await cr_service.update_lag(
        replication.id,
        lag_seconds=120.0,
        lag_bytes=0,
        db=db_session,
    )

    # Recover
    updated = await cr_service.update_lag(
        replication.id,
        lag_seconds=5.0,
        lag_bytes=100,
        db=db_session,
    )
    assert updated.status == "active"


@pytest.mark.asyncio
async def test_update_lag_normal_active_stays_active(
    db_session: AsyncSession, application: Application, cr_service: ContinuousReplicationService
):
    replication = await cr_service.setup_replication(
        app_id=application.id,
        replication_type="file_sync",
        source_config="{}",
        target_config="{}",
        db=db_session,
    )
    await cr_service.start_replication(replication.id, db_session)

    updated = await cr_service.update_lag(
        replication.id,
        lag_seconds=10.0,
        lag_bytes=500,
        db=db_session,
    )
    assert updated.status == "active"


# -- get_replication_status ---------------------------------------------------


@pytest.mark.asyncio
async def test_get_replication_status_returns_list(
    db_session: AsyncSession, application: Application, cr_service: ContinuousReplicationService
):
    await cr_service.setup_replication(
        app_id=application.id,
        replication_type="db_streaming",
        source_config="{}",
        target_config="{}",
        db=db_session,
    )
    await cr_service.setup_replication(
        app_id=application.id,
        replication_type="file_sync",
        source_config="{}",
        target_config="{}",
        db=db_session,
    )

    statuses = await cr_service.get_replication_status(application.id, db_session)
    assert len(statuses) == 2
    assert all("replication_id" in s for s in statuses)
    assert all("status" in s for s in statuses)


# -- _get_replication (via public methods) ------------------------------------


@pytest.mark.asyncio
async def test_get_replication_raises_for_nonexistent_id(
    db_session: AsyncSession, cr_service: ContinuousReplicationService
):
    with pytest.raises(ValueError, match="not found"):
        await cr_service.start_replication(uuid.uuid4(), db_session)
