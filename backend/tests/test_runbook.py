"""Tests for the RunbookEngine service."""

import json
import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application
from app.services.runbook import (
    DEFAULT_RUNBOOKS,
    STEP_TEMPLATES,
    RunbookEngine,
)


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Runbook Test Account",
        ibm_cloud_account_id=f"rb-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="encrypted",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def essential_app(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="Essential Runbook App",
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
        name="Business Runbook App",
        tier="business",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.fixture
async def critical_app(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="Critical Runbook App",
        tier="critical",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.fixture
async def always_on_app(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="Always On Runbook App",
        tier="always_on",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


engine = RunbookEngine()


# ---------- Template library tests ----------


def test_get_template_library_returns_all_step_types():
    """Template library should contain all defined step templates."""
    templates = engine.get_template_library()
    assert len(templates) == len(STEP_TEMPLATES)

    template_ids = {t["id"] for t in templates}
    for key in STEP_TEMPLATES:
        assert key in template_ids


def test_get_template_library_structure():
    """Each template should have required fields."""
    templates = engine.get_template_library()
    for t in templates:
        assert "id" in t
        assert "name" in t
        assert "description" in t
        assert "action" in t
        assert "category" in t
        assert "params" in t


def test_template_library_categories():
    """Templates should be categorized correctly."""
    templates = engine.get_template_library()
    categories = {t["category"] for t in templates}
    assert "networking" in categories
    assert "validation" in categories
    assert "notification" in categories
    assert "control" in categories
    assert "recovery" in categories


# ---------- Create default runbook tests ----------


async def test_create_default_runbook_essential(
    db_session: AsyncSession, essential_app: Application
):
    """Default essential runbook should have the correct steps."""
    runbook = await engine.create_default_runbook(
        essential_app.id, "essential", db_session
    )
    assert runbook is not None
    assert runbook.application_id == essential_app.id
    assert runbook.is_default is True
    assert "Essential" in runbook.name

    steps = json.loads(runbook.steps_json)
    assert len(steps) == len(DEFAULT_RUNBOOKS["essential"])

    step_ids = [s["step_id"] for s in steps]
    assert step_ids == DEFAULT_RUNBOOKS["essential"]

    # Verify ordering
    for i, step in enumerate(steps):
        assert step["order"] == i + 1
        assert step["status"] == "pending"


async def test_create_default_runbook_business(
    db_session: AsyncSession, business_app: Application
):
    """Default business runbook should include confirmation_gate and lb_activation."""
    runbook = await engine.create_default_runbook(
        business_app.id, "business", db_session
    )
    steps = json.loads(runbook.steps_json)
    assert len(steps) == len(DEFAULT_RUNBOOKS["business"])

    step_ids = [s["step_id"] for s in steps]
    assert "confirmation_gate" in step_ids
    assert "lb_activation" in step_ids
    assert "Business" in runbook.name


async def test_create_default_runbook_critical(
    db_session: AsyncSession, critical_app: Application
):
    """Default critical runbook should include slack_notification."""
    runbook = await engine.create_default_runbook(
        critical_app.id, "critical", db_session
    )
    steps = json.loads(runbook.steps_json)
    step_ids = [s["step_id"] for s in steps]
    assert "slack_notification" in step_ids
    assert "dns_cutover" in step_ids
    assert len(steps) == len(DEFAULT_RUNBOOKS["critical"])


async def test_create_default_runbook_always_on(
    db_session: AsyncSession, always_on_app: Application
):
    """Default always_on runbook should be the shortest (fewest steps)."""
    runbook = await engine.create_default_runbook(
        always_on_app.id, "always_on", db_session
    )
    steps = json.loads(runbook.steps_json)
    assert len(steps) == len(DEFAULT_RUNBOOKS["always_on"])

    step_ids = [s["step_id"] for s in steps]
    # Always-on doesn't need restore/provision since standby is running
    assert "restore_volumes" not in step_ids
    assert "provision_instances" not in step_ids


async def test_create_default_runbook_unknown_tier_falls_back(
    db_session: AsyncSession, essential_app: Application
):
    """An unknown tier should fall back to essential defaults."""
    runbook = await engine.create_default_runbook(
        essential_app.id, "nonexistent_tier", db_session
    )
    steps = json.loads(runbook.steps_json)
    assert len(steps) == len(DEFAULT_RUNBOOKS["essential"])


async def test_create_default_runbook_step_names_populated(
    db_session: AsyncSession, essential_app: Application
):
    """Each step should have name and description from the template."""
    runbook = await engine.create_default_runbook(
        essential_app.id, "essential", db_session
    )
    steps = json.loads(runbook.steps_json)
    for step in steps:
        assert step["name"]  # non-empty
        assert step["action"]  # non-empty
        assert step["description"]  # non-empty


# ---------- Execute runbook tests ----------


async def test_execute_runbook_completes_all_steps(
    db_session: AsyncSession, essential_app: Application
):
    """Executing a runbook should complete all steps successfully."""
    runbook = await engine.create_default_runbook(
        essential_app.id, "essential", db_session
    )

    result = await engine.execute_runbook(runbook.id, {}, db_session)
    assert result["status"] == "completed"
    assert result["steps_executed"] == result["steps_total"]
    assert result["runbook_id"] == str(runbook.id)
    assert "completed_at" in result

    # Verify execution log has entries for all steps
    log = result["execution_log"]
    assert len(log) == len(DEFAULT_RUNBOOKS["essential"])
    for entry in log:
        assert entry["status"] == "completed"
        assert entry["step"] != ""
        assert entry["executed_at"] is not None


async def test_execute_runbook_business_completes(
    db_session: AsyncSession, business_app: Application
):
    """Business runbook with confirmation gate should still complete."""
    runbook = await engine.create_default_runbook(
        business_app.id, "business", db_session
    )
    result = await engine.execute_runbook(runbook.id, {}, db_session)
    assert result["status"] == "completed"
    assert result["steps_executed"] == len(DEFAULT_RUNBOOKS["business"])


async def test_execute_runbook_not_found(db_session: AsyncSession):
    """Executing a nonexistent runbook returns failed status."""
    result = await engine.execute_runbook(uuid.uuid4(), {}, db_session)
    assert result["status"] == "failed"
    assert "error" in result


async def test_execute_runbook_log_ordering(
    db_session: AsyncSession, essential_app: Application
):
    """Execution log entries should be in correct order."""
    runbook = await engine.create_default_runbook(
        essential_app.id, "essential", db_session
    )
    result = await engine.execute_runbook(runbook.id, {}, db_session)
    log = result["execution_log"]
    orders = [entry["order"] for entry in log]
    assert orders == sorted(orders)


# ---------- get_application_runbook auto-create tests ----------


async def test_get_application_runbook_auto_creates(
    db_session: AsyncSession, essential_app: Application
):
    """get_application_runbook should auto-create a default runbook if none exists."""
    runbook = await engine.get_application_runbook(essential_app.id, db_session)
    assert runbook is not None
    assert runbook.application_id == essential_app.id
    assert runbook.is_default is True


async def test_get_application_runbook_returns_existing(
    db_session: AsyncSession, essential_app: Application
):
    """get_application_runbook should return existing default runbook without creating new."""
    # Create the first one
    first = await engine.get_application_runbook(essential_app.id, db_session)
    # Call again
    second = await engine.get_application_runbook(essential_app.id, db_session)
    assert first.id == second.id


async def test_get_application_runbook_nonexistent_app(db_session: AsyncSession):
    """get_application_runbook for nonexistent application returns None."""
    result = await engine.get_application_runbook(uuid.uuid4(), db_session)
    assert result is None


async def test_get_runbook_by_id(
    db_session: AsyncSession, essential_app: Application
):
    """get_runbook should retrieve a runbook by its ID."""
    created = await engine.create_default_runbook(
        essential_app.id, "essential", db_session
    )
    fetched = await engine.get_runbook(created.id, db_session)
    assert fetched is not None
    assert fetched.id == created.id
    assert fetched.name == created.name


async def test_get_runbook_not_found(db_session: AsyncSession):
    """get_runbook for nonexistent ID returns None."""
    result = await engine.get_runbook(uuid.uuid4(), db_session)
    assert result is None
