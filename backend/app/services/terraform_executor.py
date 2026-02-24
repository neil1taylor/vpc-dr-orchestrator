"""Terraform executor — plans, applies, and destroys Terraform configurations.

Uses real ``terraform`` CLI subprocess calls with async execution, workspace
isolation, and structured JSON output parsing.
"""

import asyncio
import json
import logging
import os
from pathlib import Path
from uuid import UUID

from jinja2 import Environment, FileSystemLoader
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.terraform_execution import TerraformExecution

logger = logging.getLogger(__name__)

# Template directory alongside this package
_TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "terraform_templates"

# Base directory for terraform workspaces
_WORKSPACE_BASE = Path("/tmp/dr-terraform")


class TerraformExecutor:
    """Manages Terraform execution lifecycle: plan, apply, destroy.

    Each execution gets an isolated workspace directory under
    ``/tmp/dr-terraform/{execution_id}/``.  The executor shells out to the
    real ``terraform`` CLI using ``asyncio.create_subprocess_exec``.
    """

    def __init__(self) -> None:
        self._jinja_env = Environment(
            loader=FileSystemLoader(str(_TEMPLATE_DIR)),
            keep_trailing_newline=True,
        )

    # -- template rendering ----------------------------------------------------

    def render_template(self, template_name: str, **variables: object) -> str:
        """Render a Jinja2 Terraform template with the given variables."""
        tmpl = self._jinja_env.get_template(template_name)
        return tmpl.render(**variables)

    # -- subprocess helper -----------------------------------------------------

    def _get_terraform_env(self) -> dict[str, str]:
        """Build environment variables for Terraform subprocess."""
        env = os.environ.copy()
        # Inject IBM Cloud API key so the IBM provider can authenticate
        if settings.ibm_cloud_api_key:
            env["TF_VAR_ibmcloud_api_key"] = settings.ibm_cloud_api_key
            # Also set IC_API_KEY which some IBM provider versions expect
            env["IC_API_KEY"] = settings.ibm_cloud_api_key
        # Disable interactive prompts
        env["TF_INPUT"] = "0"
        # Set region
        if settings.ibm_cloud_region:
            env["TF_VAR_ibmcloud_region"] = settings.ibm_cloud_region
            env["IC_REGION"] = settings.ibm_cloud_region
        return env

    async def _run_terraform(
        self,
        args: list[str],
        working_dir: str,
        *,
        timeout: int | None = None,
    ) -> tuple[int, str, str]:
        """Execute a terraform CLI command asynchronously.

        Parameters
        ----------
        args:
            Arguments to pass after the ``terraform`` binary
            (e.g. ``["init", "-input=false"]``).
        working_dir:
            The working directory for the subprocess.
        timeout:
            Maximum seconds to wait. Defaults to ``settings.terraform_timeout_seconds``.

        Returns
        -------
        tuple of (return_code, stdout, stderr)
        """
        if timeout is None:
            timeout = settings.terraform_timeout_seconds

        cmd = [settings.terraform_binary] + args
        logger.info(
            "Running terraform command: %s (cwd=%s, timeout=%ds)",
            " ".join(cmd),
            working_dir,
            timeout,
        )

        env = self._get_terraform_env()

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=working_dir,
                env=env,
            )

            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(
                    process.communicate(),
                    timeout=timeout,
                )
            except TimeoutError:
                process.kill()
                await process.wait()
                raise TimeoutError(
                    f"Terraform command timed out after {timeout}s: {' '.join(cmd)}"
                )

            stdout = stdout_bytes.decode("utf-8", errors="replace")
            stderr = stderr_bytes.decode("utf-8", errors="replace")
            return_code = process.returncode or 0

            logger.info(
                "Terraform command finished: %s (exit_code=%d, stdout=%d bytes, stderr=%d bytes)",
                " ".join(cmd),
                return_code,
                len(stdout),
                len(stderr),
            )

            if stdout:
                for line in stdout.strip().splitlines()[:50]:
                    logger.debug("terraform stdout: %s", line)
            if stderr:
                for line in stderr.strip().splitlines()[:50]:
                    logger.debug("terraform stderr: %s", line)

            return return_code, stdout, stderr

        except FileNotFoundError:
            msg = (
                f"Terraform binary not found at '{settings.terraform_binary}'. "
                "Ensure Terraform is installed and available on PATH."
            )
            logger.error(msg)
            raise RuntimeError(msg)

    def _workspace_dir(self, execution_id: UUID) -> Path:
        """Return the isolated workspace directory for an execution."""
        return _WORKSPACE_BASE / str(execution_id)

    def _ensure_workspace(self, execution_id: UUID, hcl_content: str) -> Path:
        """Create workspace directory and write HCL content."""
        workspace = self._workspace_dir(execution_id)
        workspace.mkdir(parents=True, exist_ok=True)
        hcl_path = workspace / "main.tf"
        hcl_path.write_text(hcl_content)
        return workspace

    def _build_log_entry(
        self,
        command: str,
        return_code: int,
        stdout: str,
        stderr: str,
    ) -> str:
        """Format a log entry string for a terraform command execution."""
        return (
            f"=== terraform {command} (exit_code={return_code}) ===\n"
            f"--- stdout ---\n{stdout}\n"
            f"--- stderr ---\n{stderr}\n"
        )

    def _append_log(self, execution: TerraformExecution, log_text: str) -> None:
        """Append log text to the execution's log field if available."""
        # The TerraformExecution model does not have an execution_log column,
        # so we log to the Python logger instead.
        logger.info("Execution %s log:\n%s", execution.id, log_text[:2000])

    # -- simulation helpers (used when use_mock_provider is True) ---------------

    async def _simulated_plan(
        self,
        hcl_content: str,
        working_dir: str | None,
        execution: TerraformExecution,
        db: AsyncSession,
    ) -> TerraformExecution:
        """Run a simulated plan for dev/test when terraform binary is unavailable."""
        import tempfile

        if working_dir is None:
            working_dir = tempfile.mkdtemp(prefix="tf-dr-sim-")
        Path(working_dir).mkdir(parents=True, exist_ok=True)
        hcl_path = Path(working_dir) / "main.tf"
        hcl_path.write_text(hcl_content)

        simulated_plan = {
            "format_version": "1.0",
            "terraform_version": "1.7.0",
            "planned_values": {"root_module": {"resources": []}},
            "resource_changes": [
                {
                    "address": "ibm_is_instance.dr_resource",
                    "mode": "managed",
                    "type": "ibm_is_instance",
                    "change": {"actions": ["create"]},
                }
            ],
            "hcl_path": str(hcl_path),
            "working_dir": working_dir,
            "has_changes": True,
        }
        execution.plan_json = json.dumps(simulated_plan)
        execution.status = "pending"
        await db.commit()
        await db.refresh(execution)
        return execution

    async def _simulated_apply(
        self, execution: TerraformExecution, db: AsyncSession
    ) -> TerraformExecution:
        """Run a simulated apply for dev/test."""
        import uuid as _uuid

        simulated_vsi_id = f"sim-{_uuid.uuid4().hex[:12]}"
        simulated_state = {
            "version": 4,
            "terraform_version": "1.7.0",
            "resources": [
                {
                    "mode": "managed",
                    "type": "ibm_is_instance",
                    "name": "dr_resource",
                    "provider": 'provider["registry.terraform.io/IBM-Cloud/ibm"]',
                    "instances": [
                        {"attributes": {"id": simulated_vsi_id, "status": "running"}}
                    ],
                }
            ],
        }
        execution.state_json = json.dumps(simulated_state)
        execution.output_json = json.dumps({
            "vsi_id": {"value": simulated_vsi_id},
            "private_ip": {"value": "10.240.0.5"},
        })
        execution.status = "completed"
        await db.commit()
        await db.refresh(execution)
        return execution

    async def _simulated_destroy(
        self, execution: TerraformExecution, db: AsyncSession
    ) -> TerraformExecution:
        """Run a simulated destroy for dev/test."""
        execution.state_json = json.dumps({"version": 4, "resources": []})
        execution.output_json = json.dumps({})
        execution.status = "completed"
        execution.execution_type = (
            "topology_destroy"
            if execution.execution_type == "topology_clone"
            else execution.execution_type
        )
        await db.commit()
        await db.refresh(execution)
        return execution

    # -- execution lifecycle ---------------------------------------------------

    async def plan(
        self,
        hcl_content: str,
        working_dir: str | None,
        db: AsyncSession,
        *,
        application_id: UUID | None = None,
        execution_type: str = "agent_provision",
    ) -> TerraformExecution:
        """Write HCL to an isolated workspace, run ``terraform init`` and
        ``terraform plan``, and persist the execution record.

        When ``settings.use_mock_provider`` is True, uses simulated execution
        instead of the real ``terraform`` CLI.  This enables dev/test workflows
        without requiring Terraform to be installed.

        Parameters
        ----------
        hcl_content:
            The rendered HCL configuration to plan.
        working_dir:
            Filesystem path where the HCL file should be written.  If *None*
            a workspace directory is created under ``/tmp/dr-terraform/{id}/``.
        db:
            Async database session.
        application_id:
            Optional application this execution belongs to.
        execution_type:
            One of ``agent_provision``, ``topology_clone``, ``topology_destroy``.
        """
        execution = TerraformExecution(
            application_id=application_id,
            execution_type=execution_type,
            status="planning",
        )
        db.add(execution)
        await db.flush()

        # Use simulation mode when mock provider is active (dev/test)
        if settings.use_mock_provider:
            return await self._simulated_plan(
                hcl_content, working_dir, execution, db
            )

        # Set up workspace
        if working_dir is None:
            workspace = self._ensure_workspace(execution.id, hcl_content)
            working_dir = str(workspace)
        else:
            # Write HCL to the provided directory
            Path(working_dir).mkdir(parents=True, exist_ok=True)
            hcl_path = os.path.join(working_dir, "main.tf")
            Path(hcl_path).write_text(hcl_content)

        logger.info(
            "Wrote HCL for execution %s to %s (%d bytes)",
            execution.id,
            working_dir,
            len(hcl_content),
        )

        all_logs = ""

        try:
            # --- terraform init ---------------------------------------------------
            return_code, stdout, stderr = await self._run_terraform(
                ["init", "-input=false", "-no-color"],
                working_dir,
            )
            all_logs += self._build_log_entry("init", return_code, stdout, stderr)

            if return_code != 0:
                execution.status = "failed"
                err_snippet = stderr[:2000]
                execution.error_message = (
                    f"terraform init failed (exit {return_code}): {err_snippet}"
                )
                self._append_log(execution, all_logs)
                await db.commit()
                await db.refresh(execution)
                return execution

            # --- terraform plan ---------------------------------------------------
            return_code, stdout, stderr = await self._run_terraform(
                ["plan", "-json", "-input=false", "-no-color", "-out=tfplan"],
                working_dir,
            )
            all_logs += self._build_log_entry("plan", return_code, stdout, stderr)
            self._append_log(execution, all_logs)

            # Exit code 0 = no changes, 2 = changes present, 1 = error
            if return_code == 1:
                execution.status = "failed"
                err_snippet = stderr[:2000]
                execution.error_message = (
                    f"terraform plan failed (exit {return_code}): {err_snippet}"
                )
                await db.commit()
                await db.refresh(execution)
                return execution

            # Parse the JSON plan output.
            # terraform plan -json outputs one JSON object per line (streaming).
            # The last complete JSON object with "type":"change_summary" or the
            # raw output is stored.
            plan_data = self._parse_json_stream(stdout)
            plan_data["working_dir"] = working_dir
            plan_data["has_changes"] = return_code == 2

            execution.plan_json = json.dumps(plan_data)
            execution.status = "pending"  # plan complete, awaiting apply

        except (TimeoutError, RuntimeError) as exc:
            execution.status = "failed"
            execution.error_message = str(exc)[:2000]
            self._append_log(execution, all_logs)

        await db.commit()
        await db.refresh(execution)
        logger.info(
            "Plan completed for execution %s (type=%s, status=%s)",
            execution.id,
            execution_type,
            execution.status,
        )
        return execution

    async def apply(
        self,
        execution_id: UUID,
        db: AsyncSession,
    ) -> TerraformExecution:
        """Run ``terraform apply`` for a previously planned execution.

        The execution must be in *pending* status (plan completed).
        """
        result = await db.execute(
            select(TerraformExecution).where(TerraformExecution.id == execution_id)
        )
        execution = result.scalar_one_or_none()
        if not execution:
            raise ValueError(f"Terraform execution {execution_id} not found")

        if execution.status != "pending":
            raise ValueError(
                f"Execution {execution_id} is not in pending status "
                f"(current: {execution.status})"
            )

        # Use simulation mode when mock provider is active (dev/test)
        if settings.use_mock_provider:
            return await self._simulated_apply(execution, db)

        # Determine working directory from plan_json
        plan_data = json.loads(execution.plan_json) if execution.plan_json else {}
        working_dir = plan_data.get("working_dir")
        if not working_dir or not Path(working_dir).is_dir():
            execution.status = "failed"
            execution.error_message = (
                f"Working directory not found: {working_dir}. "
                "The plan workspace may have been cleaned up."
            )
            await db.commit()
            await db.refresh(execution)
            return execution

        execution.status = "applying"
        await db.flush()

        all_logs = ""

        try:
            # Check if tfplan file exists (saved plan from plan step)
            tfplan_path = Path(working_dir) / "tfplan"
            if tfplan_path.exists():
                apply_args = ["apply", "-auto-approve", "-json", "-no-color", "tfplan"]
            else:
                apply_args = ["apply", "-auto-approve", "-json", "-no-color"]

            # --- terraform apply --------------------------------------------------
            return_code, stdout, stderr = await self._run_terraform(
                apply_args,
                working_dir,
            )
            all_logs += self._build_log_entry("apply", return_code, stdout, stderr)

            if return_code != 0:
                execution.status = "failed"
                err_snippet = stderr[:2000]
                execution.error_message = (
                    f"terraform apply failed (exit {return_code}): {err_snippet}"
                )
                self._append_log(execution, all_logs)
                await db.commit()
                await db.refresh(execution)
                return execution

            # --- Read state -------------------------------------------------------
            # Read terraform.tfstate if it exists
            state_path = Path(working_dir) / "terraform.tfstate"
            if state_path.exists():
                state_content = state_path.read_text()
                execution.state_json = state_content
            else:
                execution.state_json = json.dumps(
                    {"note": "state managed remotely or not yet written"}
                )

            # --- terraform output -------------------------------------------------
            out_code, out_stdout, out_stderr = await self._run_terraform(
                ["output", "-json", "-no-color"],
                working_dir,
            )
            all_logs += self._build_log_entry("output", out_code, out_stdout, out_stderr)
            self._append_log(execution, all_logs)

            if out_code == 0 and out_stdout.strip():
                try:
                    execution.output_json = out_stdout.strip()
                    # Validate it's valid JSON
                    json.loads(execution.output_json)
                except json.JSONDecodeError:
                    execution.output_json = json.dumps({"raw_output": out_stdout.strip()})
            else:
                execution.output_json = json.dumps({})

            execution.status = "completed"

        except (TimeoutError, RuntimeError) as exc:
            execution.status = "failed"
            execution.error_message = str(exc)[:2000]
            self._append_log(execution, all_logs)

        await db.commit()
        await db.refresh(execution)
        logger.info(
            "Apply completed for execution %s (status=%s)",
            execution.id,
            execution.status,
        )
        return execution

    async def destroy(
        self,
        execution_id: UUID,
        db: AsyncSession,
    ) -> TerraformExecution:
        """Run ``terraform destroy`` for a completed execution."""
        result = await db.execute(
            select(TerraformExecution).where(TerraformExecution.id == execution_id)
        )
        execution = result.scalar_one_or_none()
        if not execution:
            raise ValueError(f"Terraform execution {execution_id} not found")

        if execution.status not in ("completed", "failed"):
            raise ValueError(
                f"Execution {execution_id} cannot be destroyed "
                f"(current status: {execution.status})"
            )

        # Use simulation mode when mock provider is active (dev/test)
        if settings.use_mock_provider:
            return await self._simulated_destroy(execution, db)

        # Determine working directory from plan_json
        plan_data = json.loads(execution.plan_json) if execution.plan_json else {}
        working_dir = plan_data.get("working_dir")
        if not working_dir or not Path(working_dir).is_dir():
            execution.status = "failed"
            execution.error_message = (
                f"Working directory not found: {working_dir}. "
                "The workspace may have been cleaned up."
            )
            await db.commit()
            await db.refresh(execution)
            return execution

        execution.status = "applying"
        await db.flush()

        all_logs = ""

        try:
            # --- terraform destroy ------------------------------------------------
            return_code, stdout, stderr = await self._run_terraform(
                ["destroy", "-auto-approve", "-json", "-no-color"],
                working_dir,
            )
            all_logs += self._build_log_entry("destroy", return_code, stdout, stderr)
            self._append_log(execution, all_logs)

            if return_code != 0:
                execution.status = "failed"
                err_snippet = stderr[:2000]
                execution.error_message = (
                    f"terraform destroy failed (exit {return_code}): {err_snippet}"
                )
                await db.commit()
                await db.refresh(execution)
                return execution

            # Clear state and outputs after successful destroy
            execution.state_json = json.dumps({"version": 4, "resources": []})
            execution.output_json = json.dumps({})
            execution.status = "completed"
            execution.execution_type = (
                "topology_destroy"
                if execution.execution_type == "topology_clone"
                else execution.execution_type
            )

        except (TimeoutError, RuntimeError) as exc:
            execution.status = "failed"
            execution.error_message = str(exc)[:2000]
            self._append_log(execution, all_logs)

        await db.commit()
        await db.refresh(execution)
        logger.info(
            "Destroy completed for execution %s (status=%s)",
            execution.id,
            execution.status,
        )
        return execution

    # -- JSON parsing helpers --------------------------------------------------

    @staticmethod
    def _parse_json_stream(output: str) -> dict:
        """Parse streaming JSON output from ``terraform plan -json``.

        Terraform outputs one JSON object per line.  We collect all lines
        into a list and also try to extract resource changes and the
        change summary for convenient access.
        """
        messages: list[dict] = []
        resource_changes: list[dict] = []
        change_summary: dict = {}

        for line in output.strip().splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                messages.append(obj)

                msg_type = obj.get("type", "")
                if msg_type == "resource_drift" or msg_type == "planned_change":
                    change = obj.get("change", {})
                    if change:
                        resource_changes.append(change)
                elif msg_type == "change_summary":
                    change_summary = obj.get("changes", {})

            except json.JSONDecodeError:
                # Non-JSON lines are ignored (e.g. progress indicators)
                continue

        return {
            "messages": messages,
            "resource_changes": resource_changes,
            "change_summary": change_summary,
        }

    # -- queries ---------------------------------------------------------------

    async def get_execution(
        self,
        execution_id: UUID,
        db: AsyncSession,
    ) -> TerraformExecution | None:
        """Return a single execution by ID."""
        result = await db.execute(
            select(TerraformExecution).where(TerraformExecution.id == execution_id)
        )
        return result.scalar_one_or_none()

    async def list_executions(
        self,
        application_id: UUID | None,
        db: AsyncSession,
    ) -> list[TerraformExecution]:
        """List executions, optionally filtered by application."""
        stmt = select(TerraformExecution).order_by(
            TerraformExecution.created_at.desc()
        )
        if application_id is not None:
            stmt = stmt.where(TerraformExecution.application_id == application_id)
        result = await db.execute(stmt)
        return list(result.scalars().all())


terraform_executor = TerraformExecutor()
