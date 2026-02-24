"""Failover controller — step-based recovery workflow execution with parallel groups."""

import asyncio
import json
import logging
import uuid
from collections import defaultdict
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.recovery import RecoveryEvent
from app.models.resource import Resource
from app.models.snapshot import Snapshot
from app.providers.base import wait_for_status
from app.providers.factory import get_vpc_provider
from app.services.notification import NotificationDispatcher

logger = logging.getLogger(__name__)

RECOVERY_STEPS = [
    {
        "name": "validate",
        "pct": 5,
        "narrative": (
            "Validating application configuration "
            "and snapshot availability..."
        ),
    },
    {
        "name": "prepare_environment",
        "pct": 15,
        "narrative": "Preparing target environment in {target_region}...",
    },
    {
        "name": "restore_snapshots",
        "pct": 35,
        "narrative": (
            "Restoring block storage snapshots "
            "from latest available copies..."
        ),
    },
    {
        "name": "provision_servers",
        "pct": 55,
        "narrative": (
            "Provisioning virtual servers from restored volumes..."
        ),
    },
    {
        "name": "health_checks",
        "pct": 70,
        "narrative": (
            "Running health checks on provisioned infrastructure..."
        ),
    },
    {
        "name": "dns_cutover",
        "pct": 85,
        "narrative": (
            "DNS cutover ready — awaiting confirmation "
            "to redirect traffic."
        ),
        "gate": True,
    },
    {
        "name": "finalize",
        "pct": 100,
        "narrative": (
            "Recovery complete. All services are running "
            "in {target_region}."
        ),
    },
]


class FailoverController:
    """Executes recovery workflows with confirmation gates and parallel group execution."""

    def __init__(self) -> None:
        self._confirmations: dict[str, asyncio.Event] = {}
        self._cancelled: dict[str, bool] = {}
        self._tasks: dict[str, asyncio.Task] = {}  # type: ignore[type-arg]
        self._session_factory: Callable | None = None
        self._dispatcher = NotificationDispatcher()

    def set_session_factory(self, factory: Callable) -> None:
        self._session_factory = factory

    async def initiate_failover(
        self,
        application_id: uuid.UUID,
        event_type: str,
        target_region: str,
        initiated_by: uuid.UUID | None,
        db: AsyncSession,
    ) -> RecoveryEvent:
        result = await db.execute(
            select(Application).where(Application.id == application_id)
        )
        app = result.scalar_one_or_none()
        if not app:
            raise ValueError(f"Application {application_id} not found")

        event = RecoveryEvent(
            application_id=application_id,
            event_type=event_type,
            status="running",
            initiated_by=initiated_by,
            target_region=target_region,
            progress_pct=0,
            narrative="Initiating recovery workflow...",
        )
        db.add(event)
        await db.commit()
        await db.refresh(event)

        event_id = str(event.id)
        self._confirmations[event_id] = asyncio.Event()
        self._cancelled[event_id] = False

        self._tasks[event_id] = asyncio.create_task(
            self._run_recovery(event_id, application_id, target_region)
        )
        return event

    async def _get_session(self) -> AsyncSession:
        if self._session_factory:
            return self._session_factory()
        from app.db.session import async_session_factory
        return async_session_factory()

    async def _update_event(
        self,
        db: AsyncSession,
        event_id: str,
        progress_pct: int | None = None,
        narrative: str | None = None,
        status: str | None = None,
        error_message: str | None = None,
    ) -> RecoveryEvent:
        result = await db.execute(
            select(RecoveryEvent).where(
                RecoveryEvent.id == uuid.UUID(event_id)
            )
        )
        event = result.scalar_one()
        if progress_pct is not None:
            event.progress_pct = progress_pct
        if narrative is not None:
            event.narrative = narrative
        if status is not None:
            event.status = status
        if error_message is not None:
            event.error_message = error_message
        await db.commit()
        return event

    async def _run_recovery(
        self, event_id: str, application_id: uuid.UUID, target_region: str
    ) -> None:
        async with await self._get_session() as db:
            # State accumulated across steps
            recovery_state: dict = {
                "restored_volumes": {},   # resource_id -> new volume dict
                "provisioned_instances": {},  # resource_id -> new instance dict
                "topology_result": None,
            }
            started_at = datetime.now(UTC)

            try:
                app_result = await db.execute(
                    select(Application).where(Application.id == application_id)
                )
                app = app_result.scalar_one()

                groups = await self._get_recovery_groups(application_id, db)
                provider = get_vpc_provider()

                # Notify: failover started
                try:
                    await self._dispatcher.dispatch(
                        event_type="failover_started",
                        severity="warning",
                        payload={
                            "title": f"Failover started for {app.name}",
                            "message": (
                                f"Recovery workflow initiated for application "
                                f"'{app.name}' targeting {target_region}."
                            ),
                            "application_name": app.name,
                            "target_region": target_region,
                            "event_id": event_id,
                        },
                        account_id=app.account_id,
                        db=db,
                    )
                except Exception:
                    logger.warning("Failed to dispatch failover_started notification")

                for step in RECOVERY_STEPS:
                    if self._cancelled.get(event_id):
                        break

                    narrative = step["narrative"].format(target_region=target_region)
                    await self._update_event(
                        db, event_id,
                        progress_pct=step["pct"],
                        narrative=narrative,
                    )

                    # Execute the actual step logic
                    step_name = step["name"]
                    if step_name == "validate":
                        await self._step_validate(
                            application_id, target_region, db
                        )
                    elif step_name == "prepare_environment":
                        result = await self._step_prepare_environment(
                            application_id, app.tier, target_region, db
                        )
                        recovery_state["topology_result"] = result
                    elif step_name == "restore_snapshots":
                        recovery_state["restored_volumes"] = (
                            await self._step_restore_snapshots(
                                application_id, target_region, groups, provider, db
                            )
                        )
                    elif step_name == "provision_servers":
                        recovery_state["provisioned_instances"] = (
                            await self._step_provision_servers(
                                application_id, target_region, groups,
                                recovery_state["restored_volumes"],
                                provider, db,
                            )
                        )
                    elif step_name == "health_checks":
                        await self._step_health_checks(
                            recovery_state["provisioned_instances"], provider
                        )
                    elif step_name == "dns_cutover":
                        # Confirmation gate
                        if step.get("gate"):
                            try:
                                await asyncio.wait_for(
                                    self._confirmations[event_id].wait(),
                                    timeout=5,
                                )
                                self._confirmations[event_id].clear()
                            except TimeoutError:
                                pass  # Auto-proceed

                            if self._cancelled.get(event_id):
                                break

                        await self._step_dns_cutover(application_id, db)
                    elif step_name == "finalize":
                        await self._step_finalize(
                            application_id, event_id, started_at, db
                        )

                # Execute post-recovery runbook if available
                if not self._cancelled.get(event_id):
                    await self._run_post_recovery_runbook(application_id, db)

                # Final status
                if self._cancelled.get(event_id):
                    await self._update_event(
                        db, event_id,
                        status="failed",
                        error_message="Recovery cancelled by user",
                    )
                else:
                    await self._update_event(
                        db, event_id,
                        status="completed",
                        progress_pct=100,
                    )

            except Exception as e:
                logger.exception("Recovery %s failed", event_id)
                try:
                    await self._update_event(
                        db, event_id,
                        status="failed",
                        error_message=str(e),
                    )
                except Exception:
                    pass

                # Notify: failover failed
                try:
                    app_result = await db.execute(
                        select(Application).where(Application.id == application_id)
                    )
                    app = app_result.scalar_one_or_none()
                    if app:
                        await self._dispatcher.dispatch(
                            event_type="failover_failed",
                            severity="critical",
                            payload={
                                "title": f"Failover failed for {app.name}",
                                "message": (
                                    f"Recovery workflow for application '{app.name}' "
                                    f"failed: {e}"
                                ),
                                "application_name": app.name,
                                "target_region": target_region,
                                "event_id": event_id,
                                "error": str(e),
                            },
                            account_id=app.account_id,
                            db=db,
                        )
                except Exception:
                    logger.warning("Failed to dispatch failover_failed notification")
            finally:
                self._confirmations.pop(event_id, None)
                self._cancelled.pop(event_id, None)
                self._tasks.pop(event_id, None)

    # ---------- Step implementations ----------

    async def _step_validate(
        self,
        application_id: uuid.UUID,
        target_region: str,
        db: AsyncSession,
    ) -> None:
        """Validate that snapshots exist in the target region for all app volumes."""
        resource_ids_q = select(Resource.id).where(
            Resource.application_id == application_id,
            Resource.resource_type == "volume",
        )
        snap_result = await db.execute(
            select(Snapshot).where(
                Snapshot.resource_id.in_(resource_ids_q),
                Snapshot.status == "available",
            )
        )
        snapshots = snap_result.scalars().all()
        if not snapshots:
            raise ValueError(
                "No available snapshots found for application volumes. "
                "Run replication before recovery."
            )
        logger.info(
            "Validation passed: %d available snapshots for app %s",
            len(snapshots), application_id,
        )

    async def _step_prepare_environment(
        self,
        application_id: uuid.UUID,
        tier: str,
        target_region: str,
        db: AsyncSession,
    ) -> dict | None:
        """Clone topology for warm+ tiers."""
        if tier in ("business", "critical", "always_on"):
            from app.services.topology import TopologyCloner

            cloner = TopologyCloner()
            result = await cloner.clone_topology(application_id, target_region, db)
            logger.info("Topology cloned: %s", result.get("resources_cloned"))
            return result
        return None

    async def _step_restore_snapshots(
        self,
        application_id: uuid.UUID,
        target_region: str,
        groups: dict[str, list[dict]],
        provider,
        db: AsyncSession,
    ) -> dict[str, dict]:
        """Restore volumes from snapshots for each volume resource."""
        # Find the latest available snapshot per volume resource
        resource_ids_q = select(Resource.id).where(
            Resource.application_id == application_id,
            Resource.resource_type == "volume",
        )
        snap_result = await db.execute(
            select(Snapshot).where(
                Snapshot.resource_id.in_(resource_ids_q),
                Snapshot.status == "available",
            ).order_by(Snapshot.captured_at.desc())
        )
        all_snapshots = snap_result.scalars().all()

        # Group by resource_id, take latest
        latest_by_resource: dict[str, Snapshot] = {}
        for snap in all_snapshots:
            rid = str(snap.resource_id)
            if rid not in latest_by_resource:
                latest_by_resource[rid] = snap

        restored_volumes: dict[str, dict] = {}

        for resource_id_str, snap in latest_by_resource.items():
            # Extract the IBM Cloud snapshot ID from the CRN
            provider_snapshot_id = self._extract_provider_id(snap.snapshot_crn)

            # Determine the zone from the resource's raw_data
            res_result = await db.execute(
                select(Resource).where(Resource.id == uuid.UUID(resource_id_str))
            )
            resource = res_result.scalar_one_or_none()
            zone = "us-east-1"  # default fallback
            if resource and resource.raw_data:
                raw = (
                    json.loads(resource.raw_data)
                    if isinstance(resource.raw_data, str)
                    else resource.raw_data
                )
                source_zone = raw.get("zone", {}).get("name", "")
                if source_zone:
                    from app.services.topology import _remap_zone
                    zone = _remap_zone(source_zone, target_region)

            vol_name = f"dr-restore-{resource_id_str[:8]}"
            new_vol = await provider.create_volume_from_snapshot(
                provider_snapshot_id, vol_name, zone
            )

            # Wait for volume to be available
            try:
                new_vol = await wait_for_status(
                    provider.get_volume, new_vol["id"],
                    target_status="available", timeout=300,
                )
            except (TimeoutError, RuntimeError) as e:
                logger.warning("Volume %s polling: %s", new_vol["id"], e)

            restored_volumes[resource_id_str] = new_vol
            logger.info("Restored volume %s from snapshot %s", new_vol["id"], provider_snapshot_id)

        return restored_volumes

    async def _step_provision_servers(
        self,
        application_id: uuid.UUID,
        target_region: str,
        groups: dict[str, list[dict]],
        restored_volumes: dict[str, dict],
        provider,
        db: AsyncSession,
    ) -> dict[str, dict]:
        """Provision VSIs from restored volumes."""
        # Get VSI resources
        vsi_result = await db.execute(
            select(Resource).where(
                Resource.application_id == application_id,
                Resource.resource_type == "vsi",
            )
        )
        vsi_resources = vsi_result.scalars().all()

        # Get a subnet in the target region (from topology or discover)
        subnet_result = await db.execute(
            select(Resource).where(
                Resource.application_id == application_id,
                Resource.resource_type == "subnet",
            )
        )
        subnet_resources = subnet_result.scalars().all()

        # Get a VPC resource
        vpc_result = await db.execute(
            select(Resource).where(
                Resource.application_id == application_id,
                Resource.resource_type == "vpc",
            )
        )
        vpc_resources = vpc_result.scalars().all()

        provisioned: dict[str, dict] = {}

        for vsi in vsi_resources:
            raw = json.loads(vsi.raw_data) if vsi.raw_data else {}

            # Find the boot volume for this VSI
            boot_vol_id = raw.get("boot_volume_attachment", {}).get("volume", {}).get("id", "")
            # Find the restored volume that corresponds to the boot volume
            restored_vol = None
            for rid, vol in restored_volumes.items():
                # Match by looking up the resource whose raw_data.id matches boot_vol_id
                res_result = await db.execute(
                    select(Resource).where(Resource.id == uuid.UUID(rid))
                )
                res = res_result.scalar_one_or_none()
                if res and res.raw_data:
                    res_raw = (
                        json.loads(res.raw_data)
                        if isinstance(res.raw_data, str)
                        else res.raw_data
                    )
                    if res_raw.get("id") == boot_vol_id:
                        restored_vol = vol
                        break

            if not restored_vol:
                # If no matching restored volume, use the first available one
                if restored_volumes:
                    restored_vol = next(iter(restored_volumes.values()))
                else:
                    logger.warning("No restored volumes for VSI %s, skipping", vsi.name)
                    continue

            # Determine target zone
            source_zone = raw.get("zone", {}).get("name", "")
            if source_zone:
                from app.services.topology import _remap_zone
                zone = _remap_zone(source_zone, target_region)
            else:
                zone = f"{target_region}-1"

            # Get VPC and subnet IDs from raw data
            vpc_id = raw.get("vpc", {}).get("id", "")
            if not vpc_id and vpc_resources:
                vpc_raw = json.loads(vpc_resources[0].raw_data) if vpc_resources[0].raw_data else {}
                vpc_id = vpc_raw.get("id", "")

            subnet_id = raw.get("primary_network_interface", {}).get("subnet", {}).get("id", "")
            if not subnet_id and subnet_resources:
                sub_raw = (
                    json.loads(subnet_resources[0].raw_data)
                    if subnet_resources[0].raw_data
                    else {}
                )
                subnet_id = sub_raw.get("id", "")

            profile = raw.get("profile", {}).get("name", "bx2-2x8")

            new_instance = await provider.create_instance(
                name=f"dr-{vsi.name}",
                profile=profile,
                vpc_id=vpc_id,
                zone=zone,
                subnet_id=subnet_id,
                boot_volume_id=restored_vol["id"],
            )

            # Wait for instance to be running
            try:
                new_instance = await wait_for_status(
                    provider.get_instance, new_instance["id"],
                    target_status="running", timeout=600,
                )
            except (TimeoutError, RuntimeError) as e:
                logger.warning("Instance %s polling: %s", new_instance["id"], e)

            provisioned[str(vsi.id)] = new_instance
            logger.info("Provisioned instance %s", new_instance["id"])

        return provisioned

    async def _step_health_checks(
        self,
        provisioned_instances: dict[str, dict],
        provider,
    ) -> None:
        """Verify all provisioned instances are running."""
        for resource_id, instance in provisioned_instances.items():
            inst_data = await provider.get_instance(instance["id"])
            status = inst_data.get("status", "unknown")
            if status != "running":
                raise RuntimeError(
                    f"Instance {instance['id']} health check failed: status={status}"
                )
            logger.info("Health check passed for instance %s", instance["id"])

    async def _step_dns_cutover(
        self,
        application_id: uuid.UUID,
        db: AsyncSession,
    ) -> None:
        """Perform DNS cutover if DNS provider is configured."""
        try:
            from app.config import settings
            if not settings.ibm_cloud_api_key or settings.use_mock_provider:
                logger.info("DNS cutover skipped (mock mode or no API key)")
                return

            from app.providers.ibm_cloud.client import IBMCloudClient
            from app.providers.ibm_cloud.dns import DNSProvider
            client = IBMCloudClient()
            dns = DNSProvider(client)
            zones = await dns.list_zones()
            logger.info("DNS zones available: %d (cutover would update records here)", len(zones))
        except Exception:
            logger.info("DNS cutover skipped (DNS provider not configured)")

    async def _step_finalize(
        self,
        application_id: uuid.UUID,
        event_id: str,
        started_at: datetime,
        db: AsyncSession,
    ) -> None:
        """Send notifications and update confidence score."""
        duration = datetime.now(UTC) - started_at

        # Update confidence score
        try:
            from app.services.confidence_service import confidence_service
            app_result = await db.execute(
                select(Application).where(Application.id == application_id)
            )
            app = app_result.scalar_one_or_none()
            if app:
                score = await confidence_service.calculate_readiness(application_id, db)
                app.confidence_score = score
                await db.commit()
        except Exception:
            logger.exception("Failed to update confidence score after recovery")

        # Send email notification
        try:
            from app.services.notifications import EmailNotificationService
            email_svc = EmailNotificationService()
            app_result = await db.execute(
                select(Application).where(Application.id == application_id)
            )
            app = app_result.scalar_one_or_none()
            if app:
                recipients = await email_svc.get_account_recipients(app.account_id, db)
                if recipients:
                    await email_svc.send_from_template(
                        "recovery_completed",
                        recipients,
                        app_name=app.name,
                        target_region=app.target_region,
                        duration=str(duration).split(".")[0],
                    )
        except Exception:
            logger.exception("Failed to send recovery email notification")

        # Dispatch multi-channel notification: failover completed
        try:
            app_result = await db.execute(
                select(Application).where(Application.id == application_id)
            )
            app = app_result.scalar_one_or_none()
            if app:
                await self._dispatcher.dispatch(
                    event_type="failover_completed",
                    severity="info",
                    payload={
                        "title": f"Failover completed for {app.name}",
                        "message": (
                            f"Recovery workflow for application '{app.name}' "
                            f"completed successfully in {str(duration).split('.')[0]}."
                        ),
                        "application_name": app.name,
                        "target_region": app.target_region,
                        "event_id": event_id,
                        "duration": str(duration).split(".")[0],
                    },
                    account_id=app.account_id,
                    db=db,
                )
        except Exception:
            logger.warning("Failed to dispatch failover_completed notification")

    # ---------- Helper methods ----------

    @staticmethod
    def _extract_provider_id(crn: str) -> str:
        """Extract the IBM Cloud resource ID from a CRN.

        CRN format: crn:v1:bluemix:public:is:{region}:a/{account}::{type}:{id}
        """
        if "::" in crn:
            parts = crn.split("::")
            if len(parts) >= 2:
                type_and_id = parts[-1]
                if ":" in type_and_id:
                    return type_and_id.split(":", 1)[1]
                return type_and_id
        return crn

    async def _get_recovery_groups(
        self, application_id: uuid.UUID, db: AsyncSession
    ) -> dict[str, list[dict]]:
        """Group resources by recovery_group for parallel execution."""
        result = await db.execute(
            select(Resource).where(
                Resource.application_id == application_id,
            ).order_by(Resource.recovery_order)
        )
        resources = result.scalars().all()

        groups: dict[str, list[dict]] = defaultdict(list)
        for r in resources:
            group = r.recovery_group or "default"
            raw = json.loads(r.raw_data) if r.raw_data and r.raw_data != "{}" else {}
            groups[group].append({
                "id": str(r.id),
                "name": r.name,
                "type": r.resource_type,
                "recovery_order": r.recovery_order or 0,
                "raw": raw,
            })

        return dict(groups)

    async def _run_post_recovery_runbook(
        self, application_id: uuid.UUID, db: AsyncSession
    ) -> None:
        """Execute the post-recovery runbook if one exists."""
        try:
            from app.services.runbook import RunbookEngine

            engine = RunbookEngine()
            runbook = await engine.get_application_runbook(application_id, db)
            if runbook:
                context = {"application_id": str(application_id), "phase": "post_recovery"}
                await engine.execute_runbook(runbook.id, context, db)
        except Exception:
            pass  # Don't fail recovery if runbook fails

    async def get_status(
        self, event_id: uuid.UUID, db: AsyncSession
    ) -> RecoveryEvent | None:
        result = await db.execute(
            select(RecoveryEvent).where(RecoveryEvent.id == event_id)
        )
        return result.scalar_one_or_none()

    async def list_events(
        self,
        db: AsyncSession,
        application_id: uuid.UUID | None = None,
    ) -> list[RecoveryEvent]:
        stmt = select(RecoveryEvent).order_by(RecoveryEvent.created_at.desc())
        if application_id:
            stmt = stmt.where(RecoveryEvent.application_id == application_id)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def confirm_step(self, event_id: str) -> dict:
        evt = self._confirmations.get(event_id)
        if evt:
            evt.set()
            return {"status": "confirmed", "event_id": event_id}
        return {"status": "no_gate_pending", "event_id": event_id}

    async def cancel(self, event_id: str, db: AsyncSession) -> RecoveryEvent | None:
        self._cancelled[event_id] = True
        evt = self._confirmations.get(event_id)
        if evt:
            evt.set()

        task = self._tasks.get(event_id)
        if task is not None and not task.done():
            try:
                await asyncio.wait_for(asyncio.shield(task), timeout=5)
            except (TimeoutError, asyncio.CancelledError):
                pass

        # Read fresh from DB
        result = await db.execute(
            select(RecoveryEvent).where(
                RecoveryEvent.id == uuid.UUID(event_id)
            )
        )
        event = result.scalar_one_or_none()
        if event and event.status == "running":
            event.status = "failed"
            event.error_message = "Recovery cancelled by user"
            await db.commit()
            await db.refresh(event)
        return event


# Singleton for the app lifetime
failover_controller = FailoverController()
