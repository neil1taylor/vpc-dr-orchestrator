"""Tests for the TerraformExecutor service — plan, apply, destroy, and queries."""

import json
import os
import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application
from app.services.terraform_executor import TerraformExecutor


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="TF Account",
        ibm_cloud_account_id=f"test-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="enc",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def application(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="TestApp",
        tier="essential",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.fixture
def tf_executor() -> TerraformExecutor:
    return TerraformExecutor()


HCL_CONTENT = """\
resource "ibm_is_instance" "dr_agent" {
  name    = "test-agent"
  image   = "ibm-ubuntu-22-04"
  profile = "bx2-2x8"
}
"""


# -- plan ---------------------------------------------------------------------


@pytest.mark.asyncio
async def test_plan_creates_execution_with_pending_status(
    db_session: AsyncSession, application: Application, tf_executor: TerraformExecutor
):
    execution = await tf_executor.plan(
        hcl_content=HCL_CONTENT,
        working_dir=None,
        db=db_session,
        application_id=application.id,
        execution_type="agent_provision",
    )
    assert execution.status == "pending"
    assert execution.application_id == application.id
    assert execution.execution_type == "agent_provision"
    assert execution.plan_json is not None

    plan = json.loads(execution.plan_json)
    assert "resource_changes" in plan


@pytest.mark.asyncio
async def test_plan_creates_hcl_file_on_disk(
    db_session: AsyncSession, application: Application, tf_executor: TerraformExecutor
):
    execution = await tf_executor.plan(
        hcl_content=HCL_CONTENT,
        working_dir=None,
        db=db_session,
        application_id=application.id,
    )
    plan = json.loads(execution.plan_json)
    hcl_path = plan["hcl_path"]
    assert os.path.exists(hcl_path)

    with open(hcl_path) as f:
        content = f.read()
    assert "ibm_is_instance" in content


# -- apply --------------------------------------------------------------------


@pytest.mark.asyncio
async def test_apply_transitions_to_completed(
    db_session: AsyncSession, application: Application, tf_executor: TerraformExecutor
):
    execution = await tf_executor.plan(
        hcl_content=HCL_CONTENT,
        working_dir=None,
        db=db_session,
        application_id=application.id,
    )
    assert execution.status == "pending"

    applied = await tf_executor.apply(execution.id, db_session)
    assert applied.status == "completed"
    assert applied.state_json is not None
    assert applied.output_json is not None

    state = json.loads(applied.state_json)
    assert "resources" in state

    output = json.loads(applied.output_json)
    assert "vsi_id" in output


@pytest.mark.asyncio
async def test_apply_raises_for_nonexistent_execution(
    db_session: AsyncSession, tf_executor: TerraformExecutor
):
    with pytest.raises(ValueError, match="not found"):
        await tf_executor.apply(uuid.uuid4(), db_session)


@pytest.mark.asyncio
async def test_apply_raises_if_not_pending(
    db_session: AsyncSession, application: Application, tf_executor: TerraformExecutor
):
    execution = await tf_executor.plan(
        hcl_content=HCL_CONTENT,
        working_dir=None,
        db=db_session,
        application_id=application.id,
    )
    # Apply once to move to completed
    await tf_executor.apply(execution.id, db_session)

    # Attempt second apply should fail
    with pytest.raises(ValueError, match="not in pending status"):
        await tf_executor.apply(execution.id, db_session)


# -- destroy ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_destroy_transitions_topology_clone_to_topology_destroy(
    db_session: AsyncSession, application: Application, tf_executor: TerraformExecutor
):
    execution = await tf_executor.plan(
        hcl_content=HCL_CONTENT,
        working_dir=None,
        db=db_session,
        application_id=application.id,
        execution_type="topology_clone",
    )
    await tf_executor.apply(execution.id, db_session)

    destroyed = await tf_executor.destroy(execution.id, db_session)
    assert destroyed.status == "completed"
    assert destroyed.execution_type == "topology_destroy"

    state = json.loads(destroyed.state_json)
    assert state["resources"] == []


@pytest.mark.asyncio
async def test_destroy_raises_for_nonexistent_execution(
    db_session: AsyncSession, tf_executor: TerraformExecutor
):
    with pytest.raises(ValueError, match="not found"):
        await tf_executor.destroy(uuid.uuid4(), db_session)


@pytest.mark.asyncio
async def test_destroy_raises_for_pending_status(
    db_session: AsyncSession, application: Application, tf_executor: TerraformExecutor
):
    execution = await tf_executor.plan(
        hcl_content=HCL_CONTENT,
        working_dir=None,
        db=db_session,
        application_id=application.id,
    )
    # Execution is in pending state, cannot destroy
    with pytest.raises(ValueError, match="cannot be destroyed"):
        await tf_executor.destroy(execution.id, db_session)


# -- get_execution ------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_execution_returns_execution(
    db_session: AsyncSession, application: Application, tf_executor: TerraformExecutor
):
    execution = await tf_executor.plan(
        hcl_content=HCL_CONTENT,
        working_dir=None,
        db=db_session,
        application_id=application.id,
    )
    fetched = await tf_executor.get_execution(execution.id, db_session)
    assert fetched is not None
    assert fetched.id == execution.id


@pytest.mark.asyncio
async def test_get_execution_returns_none_for_nonexistent(
    db_session: AsyncSession, tf_executor: TerraformExecutor
):
    result = await tf_executor.get_execution(uuid.uuid4(), db_session)
    assert result is None


# -- list_executions ----------------------------------------------------------


@pytest.mark.asyncio
async def test_list_executions_returns_all(
    db_session: AsyncSession, application: Application, tf_executor: TerraformExecutor
):
    await tf_executor.plan(
        hcl_content=HCL_CONTENT,
        working_dir=None,
        db=db_session,
        application_id=application.id,
    )
    await tf_executor.plan(
        hcl_content=HCL_CONTENT,
        working_dir=None,
        db=db_session,
        application_id=application.id,
    )
    results = await tf_executor.list_executions(application_id=None, db=db_session)
    assert len(results) == 2


@pytest.mark.asyncio
async def test_list_executions_filters_by_application(
    db_session: AsyncSession, account: Account, tf_executor: TerraformExecutor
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

    await tf_executor.plan(
        hcl_content=HCL_CONTENT,
        working_dir=None,
        db=db_session,
        application_id=app1.id,
    )
    await tf_executor.plan(
        hcl_content=HCL_CONTENT,
        working_dir=None,
        db=db_session,
        application_id=app2.id,
    )

    result = await tf_executor.list_executions(application_id=app1.id, db=db_session)
    assert len(result) == 1
    assert result[0].application_id == app1.id
