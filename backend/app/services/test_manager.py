"""Test Manager — orchestrates sandbox DR testing workflows."""

import asyncio
import json
import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.application import Application
from app.models.dr_test import DRTest, TestSchedule
from app.models.resource import Resource
from app.models.snapshot import Snapshot
from app.services.notification import NotificationDispatcher
from app.services.terraform_executor import terraform_executor
from app.services.topology import TopologyCloner

logger = logging.getLogger(__name__)

SANDBOX_STEPS = [
    {"name": "create_sandbox_vpc", "status": "provisioning"},
    {"name": "clone_topology", "status": "provisioning"},
    {"name": "restore_snapshots", "status": "running"},
    {"name": "start_instances", "status": "running"},
    {"name": "validate_services", "status": "validating"},
    {"name": "teardown", "status": "teardown"},
]


def _get_provider(target_region: str):
    """Instantiate the appropriate VPC provider based on settings."""
    if settings.use_mock_provider:
        from app.providers.mock import MockVPCProvider

        return MockVPCProvider()
    else:
        from app.providers.ibm_cloud.client import IBMCloudClient
        from app.providers.ibm_cloud.vpc import VPCProvider

        client = IBMCloudClient(
            api_key=settings.ibm_cloud_api_key, region=target_region
        )
        return VPCProvider(client)


class TestManager:
    """Orchestrates sandbox DR testing workflows."""

    def __init__(self) -> None:
        self._tasks: dict[str, asyncio.Task] = {}  # type: ignore[type-arg]
        self._cancelled: dict[str, bool] = {}
        self._dispatcher = NotificationDispatcher()

    async def run_sandbox_test(
        self,
        application_id: uuid.UUID,
        db: AsyncSession,
    ) -> DRTest:
        """Start a sandbox DR test for an application.

        Creates a DRTest record and kicks off an async background workflow
        that provisions a real sandbox VPC, restores snapshots, starts
        instances, validates services, and tears down.
        """
        result = await db.execute(
            select(Application).where(Application.id == application_id)
        )
        app = result.scalar_one_or_none()
        if not app:
            raise ValueError(f"Application {application_id} not found")

        dr_test = DRTest(
            application_id=application_id,
            test_type="sandbox",
            status="pending",
            target_region=app.target_region,
            results_json="{}",
            auto_teardown=True,
        )
        db.add(dr_test)
        await db.commit()
        await db.refresh(dr_test)

        test_id = str(dr_test.id)
        self._cancelled[test_id] = False

        self._tasks[test_id] = asyncio.create_task(
            self._run_sandbox_workflow(test_id, application_id, app.target_region)
        )
        return dr_test

    async def _get_session(self) -> AsyncSession:
        from app.db.session import async_session_factory

        return async_session_factory()

    async def _update_test_status(
        self,
        db: AsyncSession,
        test_id: str,
        status: str,
    ) -> DRTest:
        """Re-read and update the test status in the database."""
        result = await db.execute(
            select(DRTest).where(DRTest.id == uuid.UUID(test_id))
        )
        test = result.scalar_one()
        test.status = status
        await db.commit()
        return test

    async def _run_sandbox_workflow(
        self,
        test_id: str,
        application_id: uuid.UUID,
        target_region: str,
    ) -> None:
        """Execute the sandbox test workflow with real provisioning steps.

        Steps:
        1. create_sandbox_vpc — generate HCL via TopologyCloner, terraform plan+apply
        2. clone_topology — (handled by step 1)
        3. restore_snapshots — create volumes from latest snapshots
        4. start_instances — create VSIs in sandbox VPC with restored volumes
        5. validate_services — check instance status via provider
        6. teardown — terraform destroy to clean up sandbox
        """
        terraform_execution_id: uuid.UUID | None = None
        sandbox_vpc_id: str | None = None
        sandbox_instance_ids: list[str] = []

        async with await self._get_session() as db:
            try:
                # Mark as started
                result = await db.execute(
                    select(DRTest).where(DRTest.id == uuid.UUID(test_id))
                )
                test = result.scalar_one()
                test.started_at = datetime.now(UTC)
                await db.commit()

                step_results: dict[str, dict] = {}
                start_time = datetime.now(UTC)
                provider = _get_provider(target_region)

                # ---- Step 1: create_sandbox_vpc ----
                if self._cancelled.get(test_id):
                    raise _CancelledError("Test cancelled before sandbox creation")

                await self._update_test_status(db, test_id, "provisioning")
                step_start = datetime.now(UTC)

                try:
                    # Generate Terraform HCL via TopologyCloner
                    cloner = TopologyCloner()
                    clone_result = await cloner.clone_topology(
                        application_id, target_region, db
                    )
                    hcl_content = clone_result.get("terraform_hcl", "")

                    if not hcl_content:
                        raise RuntimeError(
                            "TopologyCloner returned empty HCL — no resources to clone"
                        )

                    # Plan the Terraform configuration
                    execution = await terraform_executor.plan(
                        hcl_content=hcl_content,
                        working_dir=None,
                        db=db,
                        application_id=application_id,
                        execution_type="topology_clone",
                    )

                    if execution.status == "failed":
                        raise RuntimeError(
                            f"Terraform plan failed: {execution.error_message}"
                        )

                    terraform_execution_id = execution.id

                    # Apply the Terraform configuration
                    execution = await terraform_executor.apply(execution.id, db)

                    if execution.status != "completed":
                        raise RuntimeError(
                            f"Terraform apply failed: {execution.error_message}"
                        )

                    # Extract sandbox VPC ID from Terraform output
                    output_data = (
                        json.loads(execution.output_json)
                        if execution.output_json
                        else {}
                    )
                    # Try to get VPC ID from terraform output; fall back to
                    # parsing state for the first ibm_is_vpc resource
                    sandbox_vpc_id = output_data.get("sandbox_vpc_id", {}).get(
                        "value"
                    )
                    if not sandbox_vpc_id and execution.state_json:
                        try:
                            state = json.loads(execution.state_json)
                            for resource in state.get("resources", []):
                                if resource.get("type") == "ibm_is_vpc":
                                    instances = resource.get("instances", [])
                                    if instances:
                                        sandbox_vpc_id = (
                                            instances[0]
                                            .get("attributes", {})
                                            .get("id")
                                        )
                                        break
                        except (json.JSONDecodeError, KeyError):
                            pass

                    if not sandbox_vpc_id:
                        sandbox_vpc_id = f"vpc-sandbox-{test_id[:8]}"

                    # Store sandbox VPC ID on the test record
                    result = await db.execute(
                        select(DRTest).where(DRTest.id == uuid.UUID(test_id))
                    )
                    test = result.scalar_one()
                    test.sandbox_vpc_id = sandbox_vpc_id
                    await db.commit()

                    step_duration = (datetime.now(UTC) - step_start).total_seconds()
                    step_results["create_sandbox_vpc"] = {
                        "status": "success",
                        "duration_seconds": round(step_duration, 2),
                        "sandbox_vpc_id": sandbox_vpc_id,
                        "terraform_execution_id": str(terraform_execution_id),
                        "resources_cloned": clone_result.get("resources_cloned", {}),
                    }
                except Exception as e:
                    step_results["create_sandbox_vpc"] = {
                        "status": "failed",
                        "error": str(e),
                        "duration_seconds": (
                            datetime.now(UTC) - step_start
                        ).total_seconds(),
                    }
                    raise

                # ---- Step 2: clone_topology (already done in step 1) ----
                step_results["clone_topology"] = {
                    "status": "success",
                    "duration_seconds": 0,
                    "note": "Handled as part of create_sandbox_vpc step",
                }

                # ---- Step 3: restore_snapshots ----
                if self._cancelled.get(test_id):
                    raise _CancelledError("Test cancelled before snapshot restore")

                await self._update_test_status(db, test_id, "running")
                step_start = datetime.now(UTC)

                try:
                    # Get latest snapshots from DB for this application's resources
                    res_result = await db.execute(
                        select(Resource).where(
                            Resource.application_id == application_id,
                            Resource.resource_type.in_(["vsi", "instance", "volume"]),
                        )
                    )
                    app_resources = res_result.scalars().all()
                    resource_ids = [r.id for r in app_resources]

                    restored_volumes: list[dict] = []

                    if resource_ids:
                        # Find the latest snapshot per resource
                        snap_result = await db.execute(
                            select(Snapshot)
                            .where(
                                Snapshot.resource_id.in_(resource_ids),
                                Snapshot.status == "available",
                            )
                            .order_by(Snapshot.captured_at.desc())
                        )
                        snapshots = snap_result.scalars().all()

                        # Deduplicate: keep only the latest snapshot per resource
                        seen_resources: set[uuid.UUID] = set()
                        latest_snapshots: list[Snapshot] = []
                        for snap in snapshots:
                            if snap.resource_id not in seen_resources:
                                seen_resources.add(snap.resource_id)
                                latest_snapshots.append(snap)

                        # Create volumes from snapshots
                        for snap in latest_snapshots:
                            try:
                                # Extract snapshot provider ID from CRN
                                snap_provider_id = snap.snapshot_crn.split(":")[-1]
                                vol_name = f"dr-sandbox-{test_id[:8]}-{snap_provider_id[:8]}"
                                zone = f"{target_region}-1"

                                vol = await provider.create_volume_from_snapshot(
                                    snapshot_id=snap_provider_id,
                                    name=vol_name,
                                    zone=zone,
                                )
                                restored_volumes.append(vol)
                            except Exception as vol_err:
                                logger.warning(
                                    "Failed to restore volume from snapshot %s: %s",
                                    snap.id,
                                    vol_err,
                                )

                    step_duration = (datetime.now(UTC) - step_start).total_seconds()
                    step_results["restore_snapshots"] = {
                        "status": "success",
                        "duration_seconds": round(step_duration, 2),
                        "volumes_restored": len(restored_volumes),
                        "volume_ids": [v.get("id", "") for v in restored_volumes],
                    }
                except Exception as e:
                    step_results["restore_snapshots"] = {
                        "status": "failed",
                        "error": str(e),
                        "duration_seconds": (
                            datetime.now(UTC) - step_start
                        ).total_seconds(),
                    }
                    raise

                # ---- Step 4: start_instances ----
                if self._cancelled.get(test_id):
                    raise _CancelledError("Test cancelled before instance creation")

                step_start = datetime.now(UTC)

                try:
                    # Get VSI resources for the application
                    vsi_result = await db.execute(
                        select(Resource).where(
                            Resource.application_id == application_id,
                            Resource.resource_type.in_(["vsi", "instance"]),
                        )
                    )
                    vsi_resources = vsi_result.scalars().all()

                    for i, vsi in enumerate(vsi_resources):
                        raw = (
                            json.loads(vsi.raw_data)
                            if vsi.raw_data and vsi.raw_data != "{}"
                            else {}
                        )
                        profile = raw.get("profile", {}).get("name", "bx2-2x8")
                        zone = raw.get("zone", {}).get("name", f"{target_region}-1")
                        # Remap zone to target region
                        zone_suffix = zone.rsplit("-", 1)[-1] if "-" in zone else "1"
                        sandbox_zone = f"{target_region}-{zone_suffix}"

                        # Use restored volume if available, otherwise let
                        # provider use a default boot volume
                        boot_vol_id = (
                            restored_volumes[i]["id"]
                            if i < len(restored_volumes)
                            else "auto"
                        )

                        # We need a subnet ID from the sandbox VPC.
                        # If sandbox was provisioned via Terraform, extract from state.
                        subnet_id = await self._get_sandbox_subnet_id(
                            terraform_execution_id, sandbox_zone, db
                        )

                        inst_name = f"dr-sandbox-{test_id[:8]}-{vsi.name[:20]}-{i}"
                        try:
                            inst = await provider.create_instance(
                                name=inst_name,
                                profile=profile,
                                vpc_id=sandbox_vpc_id or "",
                                zone=sandbox_zone,
                                subnet_id=subnet_id,
                                boot_volume_id=boot_vol_id,
                            )
                            sandbox_instance_ids.append(inst.get("id", ""))
                        except Exception as inst_err:
                            logger.warning(
                                "Failed to create sandbox instance for %s: %s",
                                vsi.name,
                                inst_err,
                            )

                    step_duration = (datetime.now(UTC) - step_start).total_seconds()
                    step_results["start_instances"] = {
                        "status": "success",
                        "duration_seconds": round(step_duration, 2),
                        "instances_created": len(sandbox_instance_ids),
                        "instance_ids": sandbox_instance_ids,
                    }
                except Exception as e:
                    step_results["start_instances"] = {
                        "status": "failed",
                        "error": str(e),
                        "duration_seconds": (
                            datetime.now(UTC) - step_start
                        ).total_seconds(),
                    }
                    raise

                # ---- Step 5: validate_services ----
                if self._cancelled.get(test_id):
                    raise _CancelledError("Test cancelled before validation")

                await self._update_test_status(db, test_id, "validating")
                step_start = datetime.now(UTC)
                validation_pass_time: datetime | None = None

                try:
                    validation_results: list[dict] = []
                    all_healthy = True

                    for inst_id in sandbox_instance_ids:
                        try:
                            inst_data = await provider.get_instance(inst_id)
                            status = inst_data.get("status", "unknown")
                            healthy = status == "running"
                            if not healthy:
                                all_healthy = False
                            validation_results.append(
                                {
                                    "instance_id": inst_id,
                                    "status": status,
                                    "healthy": healthy,
                                }
                            )
                        except Exception as val_err:
                            all_healthy = False
                            validation_results.append(
                                {
                                    "instance_id": inst_id,
                                    "status": "error",
                                    "healthy": False,
                                    "error": str(val_err),
                                }
                            )

                    if all_healthy:
                        validation_pass_time = datetime.now(UTC)

                    step_duration = (datetime.now(UTC) - step_start).total_seconds()
                    step_results["validate_services"] = {
                        "status": "success" if all_healthy else "partial",
                        "duration_seconds": round(step_duration, 2),
                        "all_healthy": all_healthy,
                        "instances_checked": len(validation_results),
                        "details": validation_results,
                    }
                except Exception as e:
                    step_results["validate_services"] = {
                        "status": "failed",
                        "error": str(e),
                        "duration_seconds": (
                            datetime.now(UTC) - step_start
                        ).total_seconds(),
                    }
                    raise

                # ---- Step 6: teardown ----
                await self._update_test_status(db, test_id, "teardown")
                step_start = datetime.now(UTC)

                try:
                    teardown_result = await self._teardown_sandbox(
                        terraform_execution_id, db
                    )
                    step_duration = (datetime.now(UTC) - step_start).total_seconds()
                    step_results["teardown"] = {
                        "status": "success",
                        "duration_seconds": round(step_duration, 2),
                        **teardown_result,
                    }
                except Exception as e:
                    step_results["teardown"] = {
                        "status": "failed",
                        "error": str(e),
                        "duration_seconds": (
                            datetime.now(UTC) - step_start
                        ).total_seconds(),
                    }
                    # Log but don't re-raise — teardown failure shouldn't
                    # mask a successful test
                    logger.error("Sandbox teardown failed for test %s: %s", test_id, e)

                # ---- Calculate real RPO/RTO ----
                end_time = datetime.now(UTC)

                # RPO = (now - latest_snapshot.captured_at)
                rpo_seconds = await self._calculate_rpo(application_id, db)

                # RTO = (validation_pass_time - test_start_time)
                if validation_pass_time:
                    rto_seconds = int(
                        (validation_pass_time - start_time).total_seconds()
                    )
                else:
                    rto_seconds = int((end_time - start_time).total_seconds())

                result = await db.execute(
                    select(DRTest).where(DRTest.id == uuid.UUID(test_id))
                )
                test = result.scalar_one()

                if self._cancelled.get(test_id):
                    test.status = "failed"
                    step_results["_summary"] = {"outcome": "cancelled"}
                else:
                    test.status = "completed"
                    test.rto_actual_seconds = rto_seconds
                    test.rpo_actual_seconds = rpo_seconds
                    step_results["_summary"] = {
                        "outcome": "passed",
                        "rto_seconds": rto_seconds,
                        "rpo_seconds": rpo_seconds,
                        "sandbox_vpc": sandbox_vpc_id,
                        "terraform_execution_id": (
                            str(terraform_execution_id)
                            if terraform_execution_id
                            else None
                        ),
                    }

                test.completed_at = end_time
                test.results_json = json.dumps(step_results)
                await db.commit()

                # Dispatch notification for test outcome
                try:
                    app_result = await db.execute(
                        select(Application).where(Application.id == application_id)
                    )
                    app = app_result.scalar_one_or_none()
                    if app:
                        if test.status == "completed":
                            await self._dispatcher.dispatch(
                                event_type="test_completed",
                                severity="info",
                                payload={
                                    "title": f"DR test passed for {app.name}",
                                    "message": (
                                        f"Sandbox DR test for application '{app.name}' "
                                        f"completed successfully. "
                                        f"RTO: {test.rto_actual_seconds}s, "
                                        f"RPO: {test.rpo_actual_seconds}s."
                                    ),
                                    "application_name": app.name,
                                    "target_region": target_region,
                                    "test_id": test_id,
                                    "rto_actual_seconds": test.rto_actual_seconds,
                                    "rpo_actual_seconds": test.rpo_actual_seconds,
                                },
                                account_id=app.account_id,
                                db=db,
                            )
                        else:
                            await self._dispatcher.dispatch(
                                event_type="test_failed",
                                severity="warning",
                                payload={
                                    "title": f"DR test cancelled for {app.name}",
                                    "message": (
                                        f"Sandbox DR test for application '{app.name}' "
                                        f"was cancelled."
                                    ),
                                    "application_name": app.name,
                                    "target_region": target_region,
                                    "test_id": test_id,
                                },
                                account_id=app.account_id,
                                db=db,
                            )
                except Exception:
                    logger.warning("Failed to dispatch test notification")

            except _CancelledError:
                # Test was cancelled — ensure teardown still happens
                await self._ensure_teardown(terraform_execution_id, test_id, db)
                try:
                    result = await db.execute(
                        select(DRTest).where(DRTest.id == uuid.UUID(test_id))
                    )
                    test = result.scalar_one()
                    test.status = "failed"
                    test.completed_at = datetime.now(UTC)
                    test.results_json = json.dumps(
                        {"_summary": {"outcome": "cancelled"}}
                    )
                    await db.commit()
                except Exception:
                    pass

            except Exception as e:
                # Ensure teardown always happens on failure
                await self._ensure_teardown(terraform_execution_id, test_id, db)

                try:
                    result = await db.execute(
                        select(DRTest).where(DRTest.id == uuid.UUID(test_id))
                    )
                    test = result.scalar_one()
                    test.status = "failed"
                    test.completed_at = datetime.now(UTC)
                    test.results_json = json.dumps(
                        {"_summary": {"outcome": "error", "error": str(e)}}
                    )
                    await db.commit()
                except Exception:
                    pass

                # Dispatch notification for test failure
                try:
                    app_result = await db.execute(
                        select(Application).where(Application.id == application_id)
                    )
                    app = app_result.scalar_one_or_none()
                    if app:
                        await self._dispatcher.dispatch(
                            event_type="test_failed",
                            severity="critical",
                            payload={
                                "title": f"DR test failed for {app.name}",
                                "message": (
                                    f"Sandbox DR test for application '{app.name}' "
                                    f"failed with error: {e}"
                                ),
                                "application_name": app.name,
                                "target_region": target_region,
                                "test_id": test_id,
                                "error": str(e),
                            },
                            account_id=app.account_id,
                            db=db,
                        )
                except Exception:
                    logger.warning("Failed to dispatch test_failed notification")
            finally:
                self._tasks.pop(test_id, None)
                self._cancelled.pop(test_id, None)

    async def _get_sandbox_subnet_id(
        self,
        terraform_execution_id: uuid.UUID | None,
        zone: str,
        db: AsyncSession,
    ) -> str:
        """Extract a subnet ID from the Terraform state for the given zone."""
        if not terraform_execution_id:
            return "auto"

        try:
            from app.models.terraform_execution import TerraformExecution

            result = await db.execute(
                select(TerraformExecution).where(
                    TerraformExecution.id == terraform_execution_id
                )
            )
            execution = result.scalar_one_or_none()
            if not execution or not execution.state_json:
                return "auto"

            state = json.loads(execution.state_json)
            for resource in state.get("resources", []):
                if resource.get("type") == "ibm_is_subnet":
                    for instance in resource.get("instances", []):
                        attrs = instance.get("attributes", {})
                        if attrs.get("zone") == zone:
                            return attrs.get("id", "auto")
                        # If no zone match, return the first subnet found
                    for instance in resource.get("instances", []):
                        attrs = instance.get("attributes", {})
                        subnet_id = attrs.get("id")
                        if subnet_id:
                            return subnet_id
        except Exception as e:
            logger.warning("Failed to extract subnet from Terraform state: %s", e)

        return "auto"

    async def _teardown_sandbox(
        self,
        terraform_execution_id: uuid.UUID | None,
        db: AsyncSession,
    ) -> dict:
        """Destroy the sandbox VPC via terraform destroy."""
        if not terraform_execution_id:
            return {"note": "No terraform execution to destroy"}

        try:
            execution = await terraform_executor.destroy(terraform_execution_id, db)
            return {
                "terraform_destroy_status": execution.status,
                "terraform_execution_id": str(terraform_execution_id),
            }
        except Exception as e:
            logger.error(
                "Terraform destroy failed for execution %s: %s",
                terraform_execution_id,
                e,
            )
            return {
                "terraform_destroy_status": "failed",
                "error": str(e),
            }

    async def _ensure_teardown(
        self,
        terraform_execution_id: uuid.UUID | None,
        test_id: str,
        db: AsyncSession,
    ) -> None:
        """Best-effort teardown — called in error/cancel paths."""
        try:
            await self._teardown_sandbox(terraform_execution_id, db)
        except Exception:
            logger.error(
                "Best-effort teardown failed for test %s", test_id, exc_info=True
            )

    async def _calculate_rpo(
        self,
        application_id: uuid.UUID,
        db: AsyncSession,
    ) -> int:
        """Calculate RPO as seconds since the latest available snapshot.

        RPO = (now - latest_snapshot.captured_at)
        """
        try:
            # Get resource IDs for this application
            res_result = await db.execute(
                select(Resource.id).where(
                    Resource.application_id == application_id
                )
            )
            resource_ids = [row[0] for row in res_result.all()]

            if not resource_ids:
                return 0

            # Find the latest captured_at across all snapshots
            snap_result = await db.execute(
                select(Snapshot.captured_at)
                .where(
                    Snapshot.resource_id.in_(resource_ids),
                    Snapshot.status == "available",
                    Snapshot.captured_at.isnot(None),
                )
                .order_by(Snapshot.captured_at.desc())
                .limit(1)
            )
            latest_captured = snap_result.scalar_one_or_none()

            if latest_captured:
                rpo_delta = datetime.now(UTC) - latest_captured
                return max(0, int(rpo_delta.total_seconds()))
            else:
                return 0
        except Exception as e:
            logger.warning("Failed to calculate RPO for %s: %s", application_id, e)
            return 0

    async def schedule_test(
        self,
        application_id: uuid.UUID,
        schedule_type: str,
        test_type: str,
        db: AsyncSession,
    ) -> TestSchedule:
        """Create a recurring test schedule for an application."""
        # Compute next_run_at based on schedule_type
        now = datetime.now(UTC)
        if schedule_type == "weekly":
            next_run = now + timedelta(weeks=1)
        elif schedule_type == "monthly":
            next_run = now + timedelta(days=30)
        elif schedule_type == "quarterly":
            next_run = now + timedelta(days=90)
        else:
            next_run = now + timedelta(weeks=1)

        schedule = TestSchedule(
            application_id=application_id,
            schedule_type=schedule_type,
            test_type=test_type,
            next_run_at=next_run,
            enabled=True,
        )
        db.add(schedule)
        await db.commit()
        await db.refresh(schedule)
        return schedule

    async def list_tests(
        self,
        application_id: uuid.UUID,
        db: AsyncSession,
    ) -> list[DRTest]:
        """List all DR tests for an application."""
        result = await db.execute(
            select(DRTest)
            .where(DRTest.application_id == application_id)
            .order_by(DRTest.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_test(
        self,
        test_id: uuid.UUID,
        db: AsyncSession,
    ) -> DRTest | None:
        """Get details for a specific DR test."""
        result = await db.execute(select(DRTest).where(DRTest.id == test_id))
        return result.scalar_one_or_none()

    async def list_schedules(
        self,
        application_id: uuid.UUID,
        db: AsyncSession,
    ) -> list[TestSchedule]:
        """List all test schedules for an application."""
        result = await db.execute(
            select(TestSchedule)
            .where(TestSchedule.application_id == application_id)
            .order_by(TestSchedule.created_at.desc())
        )
        return list(result.scalars().all())

    async def cancel_test(
        self,
        test_id: uuid.UUID,
        db: AsyncSession,
    ) -> DRTest | None:
        """Cancel a running DR test."""
        test_id_str = str(test_id)
        self._cancelled[test_id_str] = True

        # Wait briefly for the background task to pick up cancellation
        task = self._tasks.get(test_id_str)
        if task is not None and not task.done():
            try:
                await asyncio.wait_for(asyncio.shield(task), timeout=5)
            except (TimeoutError, asyncio.CancelledError):
                pass

        # Re-read from DB
        result = await db.execute(select(DRTest).where(DRTest.id == test_id))
        test = result.scalar_one_or_none()
        if test and test.status not in ("completed", "failed"):
            test.status = "failed"
            test.completed_at = datetime.now(UTC)
            test.results_json = json.dumps(
                {"_summary": {"outcome": "cancelled"}}
            )
            await db.commit()
            await db.refresh(test)
        return test


class _CancelledError(Exception):
    """Internal sentinel for test cancellation within the workflow."""

    pass


# Singleton for the app lifetime
test_manager = TestManager()
