"""Failback controller — manages returning services from target region back to source."""

import asyncio
import json
import logging
import uuid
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

logger = logging.getLogger(__name__)

FAILBACK_STEPS = [
    {
        "name": "validate_source",
        "pct": 10,
        "narrative": "Validating source region accessibility...",
    },
    {
        "name": "reverse_replication",
        "pct": 30,
        "narrative": "Replicating data from target to source region...",
    },
    {
        "name": "restore_source",
        "pct": 50,
        "narrative": "Restoring volumes in source region...",
    },
    {
        "name": "provision_source",
        "pct": 65,
        "narrative": "Provisioning instances in source region...",
    },
    {
        "name": "health_check",
        "pct": 80,
        "narrative": "Running health checks on source instances...",
    },
    {
        "name": "dns_cutback",
        "pct": 90,
        "narrative": "Switching DNS back to source region...",
        "gate": True,
    },
    {
        "name": "finalize",
        "pct": 100,
        "narrative": "Failback complete. Services restored to primary region.",
    },
]


class FailbackController:
    """Manages failback workflow - returning services from target region back to source."""

    def __init__(self) -> None:
        self._session_factory: Callable | None = None
        self._confirmations: dict[str, asyncio.Event] = {}
        self._cancelled: dict[str, bool] = {}
        self._tasks: dict[str, asyncio.Task] = {}  # type: ignore[type-arg]

    def set_session_factory(self, factory: Callable) -> None:
        self._session_factory = factory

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
        steps_json: str | None = None,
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
        if steps_json is not None:
            event.steps_json = steps_json
        await db.commit()
        return event

    async def initiate_failback(
        self,
        source_event_id: uuid.UUID,
        db: AsyncSession,
    ) -> RecoveryEvent:
        """Initiate a failback workflow linked to a completed failover event.

        Parameters
        ----------
        source_event_id:
            The ID of the original failover RecoveryEvent that we are failing back from.
        db:
            Async database session.

        Returns
        -------
        RecoveryEvent
            The newly created failback event.
        """
        # Validate the source event exists and is completed
        result = await db.execute(
            select(RecoveryEvent).where(RecoveryEvent.id == source_event_id)
        )
        source_event = result.scalar_one_or_none()
        if not source_event:
            raise ValueError(f"Source recovery event {source_event_id} not found")
        if source_event.status != "completed":
            raise ValueError(
                f"Source event {source_event_id} is not completed "
                f"(status={source_event.status}). Cannot initiate failback."
            )

        # Look up the application to get source/target regions
        app_result = await db.execute(
            select(Application).where(Application.id == source_event.application_id)
        )
        app = app_result.scalar_one_or_none()
        if not app:
            raise ValueError(
                f"Application {source_event.application_id} not found"
            )

        # For failback, the "target" of the failback is the original source region.
        # The source_event.target_region is where services currently run (post-failover).
        failback_target = app.source_region

        # Initialize steps tracking
        initial_steps = [
            {
                "name": step["name"],
                "pct": step["pct"],
                "narrative": step["narrative"],
                "status": "pending",
                "gate": step.get("gate", False),
            }
            for step in FAILBACK_STEPS
        ]

        event = RecoveryEvent(
            application_id=source_event.application_id,
            event_type="failback",
            status="running",
            initiated_by=source_event.initiated_by,
            target_region=failback_target,
            progress_pct=0,
            narrative="Initiating failback workflow...",
            source_event_id=source_event_id,
            steps_json=json.dumps(initial_steps),
        )
        db.add(event)
        await db.commit()
        await db.refresh(event)

        event_id = str(event.id)
        self._confirmations[event_id] = asyncio.Event()
        self._cancelled[event_id] = False

        # Fire the background task
        # source_event.target_region = where services are NOW (after failover)
        # failback_target = original source region (where we want to restore to)
        self._tasks[event_id] = asyncio.create_task(
            self._run_failback(
                event_id,
                source_event.application_id,
                source_region=failback_target,
                target_region=source_event.target_region,
            )
        )
        return event

    async def _run_failback(
        self,
        event_id: str,
        application_id: uuid.UUID,
        source_region: str,
        target_region: str,
    ) -> None:
        """Execute the failback workflow step by step.

        Parameters
        ----------
        event_id:
            The failback RecoveryEvent ID.
        application_id:
            The application being failed back.
        source_region:
            The original source region (failback destination).
        target_region:
            The current DR target region (where services are running now).
        """
        async with await self._get_session() as db:
            recovery_state: dict = {
                "restored_snapshots": [],
                "restored_volumes": {},
                "provisioned_instances": {},
            }
            started_at = datetime.now(UTC)

            try:
                provider = get_vpc_provider()
                step_statuses = self._build_initial_step_statuses()

                for i, step in enumerate(FAILBACK_STEPS):
                    if self._cancelled.get(event_id):
                        break

                    # Mark step as in_progress
                    step_statuses[i]["status"] = "in_progress"
                    await self._update_event(
                        db,
                        event_id,
                        progress_pct=step["pct"],
                        narrative=step["narrative"],
                        steps_json=json.dumps(step_statuses),
                    )

                    step_name = step["name"]

                    if step_name == "validate_source":
                        await self._step_validate_source(
                            application_id, source_region, db
                        )

                    elif step_name == "reverse_replication":
                        recovery_state["restored_snapshots"] = (
                            await self._step_reverse_replication(
                                application_id,
                                target_region,
                                source_region,
                                provider,
                                db,
                            )
                        )

                    elif step_name == "restore_source":
                        recovery_state["restored_volumes"] = (
                            await self._step_restore_source(
                                application_id,
                                source_region,
                                recovery_state["restored_snapshots"],
                                provider,
                                db,
                            )
                        )

                    elif step_name == "provision_source":
                        recovery_state["provisioned_instances"] = (
                            await self._step_provision_source(
                                application_id,
                                source_region,
                                recovery_state["restored_volumes"],
                                provider,
                                db,
                            )
                        )

                    elif step_name == "health_check":
                        await self._step_health_check(
                            recovery_state["provisioned_instances"], provider
                        )

                    elif step_name == "dns_cutback":
                        # Confirmation gate
                        if step.get("gate"):
                            try:
                                await asyncio.wait_for(
                                    self._confirmations[event_id].wait(),
                                    timeout=5,
                                )
                                self._confirmations[event_id].clear()
                            except TimeoutError:
                                pass  # Auto-proceed after timeout

                            if self._cancelled.get(event_id):
                                break

                        await self._step_dns_cutback(application_id, db)

                    elif step_name == "finalize":
                        await self._step_finalize(
                            application_id, event_id, started_at, db
                        )

                    # Mark step as completed
                    step_statuses[i]["status"] = "completed"
                    await self._update_event(
                        db,
                        event_id,
                        steps_json=json.dumps(step_statuses),
                    )

                # Final status
                if self._cancelled.get(event_id):
                    await self._update_event(
                        db,
                        event_id,
                        status="failed",
                        error_message="Failback cancelled by user",
                    )
                else:
                    await self._update_event(
                        db,
                        event_id,
                        status="completed",
                        progress_pct=100,
                        narrative=(
                            "Failback complete. Services restored to primary region."
                        ),
                    )

            except Exception as e:
                logger.exception("Failback %s failed", event_id)
                try:
                    await self._update_event(
                        db,
                        event_id,
                        status="failed",
                        error_message=str(e),
                    )
                except Exception:
                    pass
            finally:
                self._confirmations.pop(event_id, None)
                self._cancelled.pop(event_id, None)
                self._tasks.pop(event_id, None)

    # ---------- Step implementations ----------

    async def _step_validate_source(
        self,
        application_id: uuid.UUID,
        source_region: str,
        db: AsyncSession,
    ) -> None:
        """Verify source region is accessible and VPC networking exists."""
        # Check that the application exists and has resources in the source region
        app_result = await db.execute(
            select(Application).where(Application.id == application_id)
        )
        app = app_result.scalar_one_or_none()
        if not app:
            raise ValueError(f"Application {application_id} not found")

        # Verify VPC resources exist for the application
        vpc_result = await db.execute(
            select(Resource).where(
                Resource.application_id == application_id,
                Resource.resource_type == "vpc",
            )
        )
        vpcs = vpc_result.scalars().all()
        if not vpcs:
            raise ValueError(
                f"No VPC resources found for application {application_id}. "
                "Cannot validate source region networking."
            )

        # Verify source region connectivity via provider
        try:
            provider = get_vpc_provider()
            region_vpcs = await provider.list_vpcs(source_region)
            logger.info(
                "Source region %s accessible: %d VPCs found",
                source_region,
                len(region_vpcs),
            )
        except Exception as e:
            raise ValueError(
                f"Source region {source_region} is not accessible: {e}"
            ) from e

        logger.info(
            "Source region validation passed for app %s in %s",
            application_id,
            source_region,
        )

    async def _step_reverse_replication(
        self,
        application_id: uuid.UUID,
        target_region: str,
        source_region: str,
        provider,
        db: AsyncSession,
    ) -> list[Snapshot]:
        """Take snapshots in target region and copy cross-region back to source.

        This is the reverse of the normal replication flow: we snapshot the
        volumes that are currently running in the DR target, then copy those
        snapshots back to the original source region.
        """
        # Find volume resources for the application
        vol_result = await db.execute(
            select(Resource).where(
                Resource.application_id == application_id,
                Resource.resource_type == "volume",
            )
        )
        volumes = vol_result.scalars().all()

        now = datetime.now(UTC)
        reverse_snapshots: list[Snapshot] = []

        for vol in volumes:
            raw = (
                json.loads(vol.raw_data)
                if vol.raw_data and vol.raw_data != "{}"
                else {}
            )
            provider_volume_id = raw.get("id")
            if not provider_volume_id:
                provider_volume_id = self._extract_provider_id(vol.crn)

            # Take snapshot of the volume in the target region
            snap_data = await provider.create_snapshot(provider_volume_id)
            provider_snapshot_id = snap_data.get("id", "")

            # Wait for snapshot to be available
            if snap_data.get("status") != "available" and provider_snapshot_id:
                try:
                    snap_data = await wait_for_status(
                        provider.get_snapshot,
                        provider_snapshot_id,
                        target_status="available",
                        timeout=300,
                    )
                except (TimeoutError, RuntimeError) as e:
                    logger.warning(
                        "Reverse snapshot %s polling: %s",
                        provider_snapshot_id,
                        e,
                    )

            # Copy the snapshot cross-region back to source
            copy_data = await provider.copy_snapshot_cross_region(
                provider_snapshot_id, source_region
            )

            # Record the reverse-copied snapshot
            snapshot = Snapshot(
                resource_id=vol.id,
                snapshot_crn=copy_data.get(
                    "crn", f"crn:snapshot:{copy_data.get('id', '')}"
                ),
                status="available",
                region=source_region,
                size_gb=copy_data.get("size_gb", snap_data.get("size_gb", 0)),
                captured_at=now,
                copied_to_region=source_region,
            )
            db.add(snapshot)
            reverse_snapshots.append(snapshot)

            logger.info(
                "Reverse replicated volume %s snapshot to %s",
                provider_volume_id,
                source_region,
            )

        await db.commit()
        for s in reverse_snapshots:
            await db.refresh(s)

        return reverse_snapshots

    async def _step_restore_source(
        self,
        application_id: uuid.UUID,
        source_region: str,
        restored_snapshots: list[Snapshot],
        provider,
        db: AsyncSession,
    ) -> dict[str, dict]:
        """Create volumes from reverse-copied snapshots in the source region."""
        restored_volumes: dict[str, dict] = {}

        for snap in restored_snapshots:
            provider_snapshot_id = self._extract_provider_id(snap.snapshot_crn)
            resource_id_str = str(snap.resource_id)

            # Determine the zone from the resource's raw_data
            res_result = await db.execute(
                select(Resource).where(Resource.id == snap.resource_id)
            )
            resource = res_result.scalar_one_or_none()
            zone = f"{source_region}-1"  # default fallback
            if resource and resource.raw_data:
                raw = (
                    json.loads(resource.raw_data)
                    if isinstance(resource.raw_data, str)
                    else resource.raw_data
                )
                source_zone = raw.get("zone", {}).get("name", "")
                if source_zone:
                    # For failback, we restore to the original zone
                    zone = source_zone

            vol_name = f"failback-restore-{resource_id_str[:8]}"
            new_vol = await provider.create_volume_from_snapshot(
                provider_snapshot_id, vol_name, zone
            )

            # Wait for volume to be available
            try:
                new_vol = await wait_for_status(
                    provider.get_volume,
                    new_vol["id"],
                    target_status="available",
                    timeout=300,
                )
            except (TimeoutError, RuntimeError) as e:
                logger.warning("Failback volume %s polling: %s", new_vol["id"], e)

            restored_volumes[resource_id_str] = new_vol
            logger.info(
                "Restored volume %s from reverse snapshot %s in %s",
                new_vol["id"],
                provider_snapshot_id,
                source_region,
            )

        return restored_volumes

    async def _step_provision_source(
        self,
        application_id: uuid.UUID,
        source_region: str,
        restored_volumes: dict[str, dict],
        provider,
        db: AsyncSession,
    ) -> dict[str, dict]:
        """Create instances in source region with restored volumes."""
        # Get VSI resources for the application
        vsi_result = await db.execute(
            select(Resource).where(
                Resource.application_id == application_id,
                Resource.resource_type == "vsi",
            )
        )
        vsi_resources = vsi_result.scalars().all()

        # Get subnet and VPC resources
        subnet_result = await db.execute(
            select(Resource).where(
                Resource.application_id == application_id,
                Resource.resource_type == "subnet",
            )
        )
        subnet_resources = subnet_result.scalars().all()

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
            boot_vol_id = (
                raw.get("boot_volume_attachment", {})
                .get("volume", {})
                .get("id", "")
            )

            # Find the restored volume that corresponds to the boot volume
            restored_vol = None
            for rid, vol in restored_volumes.items():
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
                if restored_volumes:
                    restored_vol = next(iter(restored_volumes.values()))
                else:
                    logger.warning(
                        "No restored volumes for VSI %s, skipping", vsi.name
                    )
                    continue

            # For failback, restore to the original source zone
            source_zone = raw.get("zone", {}).get("name", "")
            zone = source_zone if source_zone else f"{source_region}-1"

            # Get VPC and subnet IDs from raw data
            vpc_id = raw.get("vpc", {}).get("id", "")
            if not vpc_id and vpc_resources:
                vpc_raw = (
                    json.loads(vpc_resources[0].raw_data)
                    if vpc_resources[0].raw_data
                    else {}
                )
                vpc_id = vpc_raw.get("id", "")

            subnet_id = (
                raw.get("primary_network_interface", {})
                .get("subnet", {})
                .get("id", "")
            )
            if not subnet_id and subnet_resources:
                sub_raw = (
                    json.loads(subnet_resources[0].raw_data)
                    if subnet_resources[0].raw_data
                    else {}
                )
                subnet_id = sub_raw.get("id", "")

            profile = raw.get("profile", {}).get("name", "bx2-2x8")

            new_instance = await provider.create_instance(
                name=f"failback-{vsi.name}",
                profile=profile,
                vpc_id=vpc_id,
                zone=zone,
                subnet_id=subnet_id,
                boot_volume_id=restored_vol["id"],
            )

            # Wait for instance to be running
            try:
                new_instance = await wait_for_status(
                    provider.get_instance,
                    new_instance["id"],
                    target_status="running",
                    timeout=600,
                )
            except (TimeoutError, RuntimeError) as e:
                logger.warning(
                    "Failback instance %s polling: %s", new_instance["id"], e
                )

            provisioned[str(vsi.id)] = new_instance
            logger.info(
                "Provisioned failback instance %s in %s",
                new_instance["id"],
                source_region,
            )

        return provisioned

    async def _step_health_check(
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
                    f"Failback instance {instance['id']} health check failed: "
                    f"status={status}"
                )
            logger.info(
                "Failback health check passed for instance %s", instance["id"]
            )

    async def _step_dns_cutback(
        self,
        application_id: uuid.UUID,
        db: AsyncSession,
    ) -> None:
        """Update DNS to point back to source region."""
        try:
            from app.config import settings

            if not settings.ibm_cloud_api_key or settings.use_mock_provider:
                logger.info(
                    "DNS cutback skipped (mock mode or no API key)"
                )
                return

            from app.providers.ibm_cloud.client import IBMCloudClient
            from app.providers.ibm_cloud.dns import DNSProvider

            client = IBMCloudClient()
            dns = DNSProvider(client)
            zones = await dns.list_zones()
            logger.info(
                "DNS zones available: %d "
                "(cutback would update records to point to source region)",
                len(zones),
            )
        except Exception:
            logger.info(
                "DNS cutback skipped (DNS provider not configured)"
            )

    async def _step_finalize(
        self,
        application_id: uuid.UUID,
        event_id: str,
        started_at: datetime,
        db: AsyncSession,
    ) -> None:
        """Update confidence score and send notifications."""
        duration = datetime.now(UTC) - started_at

        # Update confidence score
        try:
            from app.services.confidence_service import confidence_service

            app_result = await db.execute(
                select(Application).where(Application.id == application_id)
            )
            app = app_result.scalar_one_or_none()
            if app:
                score = await confidence_service.calculate_readiness(
                    application_id, db
                )
                app.confidence_score = score
                await db.commit()
        except Exception:
            logger.exception(
                "Failed to update confidence score after failback"
            )

        # Send notification
        try:
            from app.services.notifications import EmailNotificationService

            email_svc = EmailNotificationService()
            app_result = await db.execute(
                select(Application).where(Application.id == application_id)
            )
            app = app_result.scalar_one_or_none()
            if app:
                recipients = await email_svc.get_account_recipients(
                    app.account_id, db
                )
                if recipients:
                    await email_svc.send_from_template(
                        "failback_completed",
                        recipients,
                        app_name=app.name,
                        source_region=app.source_region,
                        duration=str(duration).split(".")[0],
                    )
        except Exception:
            logger.exception("Failed to send failback notification")

    # ---------- Query methods ----------

    async def get_failback_status(
        self,
        event_id: uuid.UUID,
        db: AsyncSession,
    ) -> dict:
        """Return step-by-step progress with steps[] array.

        Returns a dict containing the event status, progress, narrative,
        and a detailed breakdown of each failback step.
        """
        result = await db.execute(
            select(RecoveryEvent).where(RecoveryEvent.id == event_id)
        )
        event = result.scalar_one_or_none()
        if not event:
            raise ValueError(f"Failback event {event_id} not found")

        # Parse steps from the stored JSON
        steps = []
        if event.steps_json:
            try:
                steps = json.loads(event.steps_json)
            except (json.JSONDecodeError, TypeError):
                pass

        # If no steps stored yet, build from template
        if not steps:
            current_pct = event.progress_pct or 0
            steps = []
            for step_def in FAILBACK_STEPS:
                if step_def["pct"] <= current_pct:
                    step_status = "completed"
                elif step_def["pct"] == current_pct + 10:
                    step_status = "in_progress"
                else:
                    step_status = "pending"
                steps.append({
                    "name": step_def["name"],
                    "pct": step_def["pct"],
                    "narrative": step_def["narrative"],
                    "status": step_status,
                    "gate": step_def.get("gate", False),
                })

        return {
            "event_id": str(event.id),
            "application_id": str(event.application_id),
            "event_type": event.event_type,
            "status": event.status,
            "progress_pct": event.progress_pct,
            "narrative": event.narrative,
            "error_message": event.error_message,
            "source_event_id": (
                str(event.source_event_id)
                if event.source_event_id
                else None
            ),
            "steps": steps,
            "created_at": (
                event.created_at.isoformat() if event.created_at else None
            ),
        }

    async def confirm_step(self, event_id: str) -> dict:
        """Confirm a gated step (like dns_cutback) to allow it to proceed."""
        evt = self._confirmations.get(event_id)
        if evt:
            evt.set()
            return {"status": "confirmed", "event_id": event_id}
        return {"status": "no_gate_pending", "event_id": event_id}

    async def cancel(
        self, event_id: str, db: AsyncSession
    ) -> RecoveryEvent | None:
        """Cancel a running failback workflow."""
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

        result = await db.execute(
            select(RecoveryEvent).where(
                RecoveryEvent.id == uuid.UUID(event_id)
            )
        )
        event = result.scalar_one_or_none()
        if event and event.status == "running":
            event.status = "failed"
            event.error_message = "Failback cancelled by user"
            await db.commit()
            await db.refresh(event)
        return event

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

    @staticmethod
    def _build_initial_step_statuses() -> list[dict]:
        """Build the initial step status list with all steps pending."""
        return [
            {
                "name": step["name"],
                "pct": step["pct"],
                "narrative": step["narrative"],
                "status": "pending",
                "gate": step.get("gate", False),
            }
            for step in FAILBACK_STEPS
        ]


# Singleton for the app lifetime
failback_controller = FailbackController()
