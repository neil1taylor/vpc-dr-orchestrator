"""Tests for the RetentionPolicyService."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application
from app.models.resource import Resource
from app.models.snapshot import Snapshot
from app.services.retention import RETENTION_POLICIES, RetentionPolicyService


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Retention Test Account",
        ibm_cloud_account_id=f"ret-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="encrypted",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def essential_app(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="Essential Retention App",
        tier="essential",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.fixture
async def business_app(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="Business Retention App",
        tier="business",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.fixture
async def app_with_snapshots(
    db_session: AsyncSession, account: Account
) -> tuple[Application, Resource, list[Snapshot]]:
    """Application with a volume resource and multiple snapshots at varying ages."""
    app = Application(
        name="Retention Snapshots App",
        tier="essential",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()

    vol = Resource(
        crn=f"crn:v1:volume:{uuid.uuid4()}",
        name="retention-vol",
        resource_type="volume",
        region="us-south",
        vpc_id="vpc-001",
        status="available",
        application_id=app.id,
        account_id=account.id,
    )
    db_session.add(vol)
    await db_session.flush()

    now = datetime.now(UTC)
    snapshots = []

    # Recent snapshot (1 hour ago) — should NOT be expired for essential (7d retention)
    recent = Snapshot(
        resource_id=vol.id,
        snapshot_crn=f"crn:v1:snap:recent-{uuid.uuid4()}",
        status="available",
        region="us-south",
        size_gb=10,
        captured_at=now - timedelta(hours=1),
    )
    db_session.add(recent)
    snapshots.append(recent)

    # Old snapshot (8 days ago) — SHOULD be expired for essential (7d = 168h retention)
    old = Snapshot(
        resource_id=vol.id,
        snapshot_crn=f"crn:v1:snap:old-{uuid.uuid4()}",
        status="available",
        region="us-south",
        size_gb=10,
        captured_at=now - timedelta(days=8),
    )
    db_session.add(old)
    snapshots.append(old)

    # Very old snapshot (60 days ago) — definitely expired
    very_old = Snapshot(
        resource_id=vol.id,
        snapshot_crn=f"crn:v1:snap:vold-{uuid.uuid4()}",
        status="available",
        region="us-south",
        size_gb=10,
        captured_at=now - timedelta(days=60),
    )
    db_session.add(very_old)
    snapshots.append(very_old)

    await db_session.flush()
    return app, vol, snapshots


service = RetentionPolicyService()


# ---------- get_policy tests ----------


def test_get_policy_essential():
    """Essential tier should have daily retention of 7 days (168h)."""
    policy = service.get_policy("essential")
    assert len(policy) == 1
    assert policy[0][0] == "daily"
    assert policy[0][1] == 7 * 24  # 168 hours


def test_get_policy_business():
    """Business tier should have frequent (48h) and daily (30d) retention."""
    policy = service.get_policy("business")
    assert len(policy) == 2
    labels = [p[0] for p in policy]
    assert "frequent" in labels
    assert "daily" in labels
    # Daily should be 30 * 24 = 720h
    daily = next(p for p in policy if p[0] == "daily")
    assert daily[1] == 30 * 24


def test_get_policy_critical():
    """Critical tier should have frequent (72h) and daily (90d) retention."""
    policy = service.get_policy("critical")
    assert len(policy) == 2
    # Daily: 90 * 24 = 2160h
    daily = next(p for p in policy if p[0] == "daily")
    assert daily[1] == 90 * 24


def test_get_policy_always_on():
    """Always-on tier should have continuous (168h) and daily (365d) retention."""
    policy = service.get_policy("always_on")
    assert len(policy) == 2
    daily = next(p for p in policy if p[0] == "daily")
    assert daily[1] == 365 * 24


def test_get_policy_unknown_falls_back_to_essential():
    """An unknown tier should fall back to essential policy."""
    policy = service.get_policy("nonexistent")
    essential_policy = service.get_policy("essential")
    assert policy == essential_policy


def test_get_policy_returns_correct_structure():
    """All tier policies should have the expected structure."""
    for tier in RETENTION_POLICIES:
        policy = service.get_policy(tier)
        assert isinstance(policy, list)
        for label, hours in policy:
            assert isinstance(label, str)
            assert isinstance(hours, int)
            assert hours > 0


# ---------- compute_expiry tests ----------


def test_compute_expiry_essential():
    """Essential tier expiry should be 7 days after capture."""
    captured = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    expiry = service.compute_expiry("essential", captured)
    expected = captured + timedelta(hours=7 * 24)
    assert expiry == expected


def test_compute_expiry_business():
    """Business tier expiry should use the longest retention window (30d = 720h)."""
    captured = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    expiry = service.compute_expiry("business", captured)
    expected = captured + timedelta(hours=30 * 24)
    assert expiry == expected


def test_compute_expiry_critical():
    """Critical tier expiry should use 90d retention."""
    captured = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    expiry = service.compute_expiry("critical", captured)
    expected = captured + timedelta(hours=90 * 24)
    assert expiry == expected


def test_compute_expiry_always_on():
    """Always-on tier expiry should use 365d retention."""
    captured = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    expiry = service.compute_expiry("always_on", captured)
    expected = captured + timedelta(hours=365 * 24)
    assert expiry == expected


def test_compute_expiry_uses_max_retention_window():
    """compute_expiry should use the longest retention window for the tier."""
    for tier, policies in RETENTION_POLICIES.items():
        max_hours = max(h for _, h in policies)
        captured = datetime(2026, 6, 15, 0, 0, 0, tzinfo=UTC)
        expiry = service.compute_expiry(tier, captured)
        assert expiry == captured + timedelta(hours=max_hours)


# ---------- apply_retention tests ----------


async def test_apply_retention_marks_expired(
    db_session: AsyncSession, app_with_snapshots: tuple
):
    """apply_retention should mark snapshots older than retention window as expired."""
    app, vol, snapshots = app_with_snapshots

    result = await service.apply_retention(app.id, db_session)
    assert result["total_checked"] == 3
    # The 8-day and 60-day snapshots should be expired (essential = 7d retention)
    assert result["marked_expired"] == 2

    # Refresh snapshots from DB
    await db_session.refresh(snapshots[0])  # recent
    await db_session.refresh(snapshots[1])  # 8 days old
    await db_session.refresh(snapshots[2])  # 60 days old

    assert snapshots[0].status == "available"
    assert snapshots[1].status == "expired"
    assert snapshots[2].status == "expired"


async def test_apply_retention_sets_expiry_and_tier(
    db_session: AsyncSession, app_with_snapshots: tuple
):
    """apply_retention should set retention_tier and expires_at on snapshots."""
    app, vol, snapshots = app_with_snapshots

    await service.apply_retention(app.id, db_session)

    for snap in snapshots:
        await db_session.refresh(snap)
        assert snap.retention_tier == "essential"
        assert snap.expires_at is not None


async def test_apply_retention_no_app_returns_zero(db_session: AsyncSession):
    """apply_retention for nonexistent app returns zero counts."""
    result = await service.apply_retention(uuid.uuid4(), db_session)
    assert result["marked_expired"] == 0
    assert result["total_checked"] == 0


async def test_apply_retention_idempotent(
    db_session: AsyncSession, app_with_snapshots: tuple
):
    """Running apply_retention twice should not double-mark snapshots."""
    app, vol, snapshots = app_with_snapshots

    await service.apply_retention(app.id, db_session)
    result2 = await service.apply_retention(app.id, db_session)

    # Second run: already-expired snapshots are not re-counted
    assert result2["marked_expired"] == 0


async def test_apply_retention_skips_already_expired(
    db_session: AsyncSession, account: Account
):
    """Snapshots already in expired status should not be marked again."""
    app = Application(
        name="Already Expired App",
        tier="essential",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()

    vol = Resource(
        crn=f"crn:v1:volume:{uuid.uuid4()}",
        name="expired-vol",
        resource_type="volume",
        region="us-south",
        vpc_id="vpc-001",
        status="available",
        application_id=app.id,
        account_id=account.id,
    )
    db_session.add(vol)
    await db_session.flush()

    # Already expired snapshot
    snap = Snapshot(
        resource_id=vol.id,
        snapshot_crn=f"crn:v1:snap:{uuid.uuid4()}",
        status="expired",
        region="us-south",
        size_gb=10,
        captured_at=datetime.now(UTC) - timedelta(days=30),
    )
    db_session.add(snap)
    await db_session.flush()

    # apply_retention only checks status == "available"
    result = await service.apply_retention(app.id, db_session)
    assert result["total_checked"] == 0
    assert result["marked_expired"] == 0


# ---------- cleanup_expired tests ----------


async def test_cleanup_expired_marks_globally(
    db_session: AsyncSession, account: Account
):
    """cleanup_expired should mark all snapshots past their expires_at."""
    app = Application(
        name="Cleanup App",
        tier="essential",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()

    vol = Resource(
        crn=f"crn:v1:volume:{uuid.uuid4()}",
        name="cleanup-vol",
        resource_type="volume",
        region="us-south",
        vpc_id="vpc-001",
        status="available",
        application_id=app.id,
        account_id=account.id,
    )
    db_session.add(vol)
    await db_session.flush()

    now = datetime.now(UTC)

    # Snapshot with past expiry (should be cleaned up)
    expired_snap = Snapshot(
        resource_id=vol.id,
        snapshot_crn=f"crn:v1:snap:exp-{uuid.uuid4()}",
        status="available",
        region="us-south",
        size_gb=10,
        captured_at=now - timedelta(days=30),
        expires_at=now - timedelta(hours=1),  # expired 1 hour ago
    )
    db_session.add(expired_snap)

    # Snapshot with future expiry (should NOT be cleaned up)
    valid_snap = Snapshot(
        resource_id=vol.id,
        snapshot_crn=f"crn:v1:snap:valid-{uuid.uuid4()}",
        status="available",
        region="us-south",
        size_gb=10,
        captured_at=now - timedelta(hours=1),
        expires_at=now + timedelta(days=7),  # still valid
    )
    db_session.add(valid_snap)

    # Snapshot with no expiry set (should NOT be cleaned up)
    no_expiry_snap = Snapshot(
        resource_id=vol.id,
        snapshot_crn=f"crn:v1:snap:noexp-{uuid.uuid4()}",
        status="available",
        region="us-south",
        size_gb=10,
        captured_at=now - timedelta(days=2),
    )
    db_session.add(no_expiry_snap)
    await db_session.flush()

    count = await service.cleanup_expired(db_session)
    assert count == 1

    await db_session.refresh(expired_snap)
    await db_session.refresh(valid_snap)
    await db_session.refresh(no_expiry_snap)

    assert expired_snap.status == "deleted"
    assert valid_snap.status == "available"
    assert no_expiry_snap.status == "available"


async def test_cleanup_expired_skips_already_deleted(
    db_session: AsyncSession, account: Account
):
    """cleanup_expired should not re-process already deleted snapshots."""
    app = Application(
        name="Cleanup Already Deleted App",
        tier="essential",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()

    vol = Resource(
        crn=f"crn:v1:volume:{uuid.uuid4()}",
        name="already-del-vol",
        resource_type="volume",
        region="us-south",
        vpc_id="vpc-001",
        status="available",
        application_id=app.id,
        account_id=account.id,
    )
    db_session.add(vol)
    await db_session.flush()

    now = datetime.now(UTC)
    snap = Snapshot(
        resource_id=vol.id,
        snapshot_crn=f"crn:v1:snap:{uuid.uuid4()}",
        status="deleted",
        region="us-south",
        size_gb=10,
        captured_at=now - timedelta(days=30),
        expires_at=now - timedelta(days=1),
    )
    db_session.add(snap)
    await db_session.flush()

    count = await service.cleanup_expired(db_session)
    assert count == 0


async def test_cleanup_expired_with_no_snapshots(db_session: AsyncSession):
    """cleanup_expired with no snapshots in DB returns 0."""
    count = await service.cleanup_expired(db_session)
    assert count == 0
