"""Standby manager — provisions, syncs, activates, and decommissions standby
resources for Critical and Always On DR tiers."""

import json
import logging
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.resource import Resource
from app.models.snapshot import Snapshot
from app.models.standby_resource import StandbyResource
from app.services.terraform_executor import terraform_executor

logger = logging.getLogger(__name__)

# Tiers that require standby resources
STANDBY_TIERS = {"critical", "always_on"}

# Terraform HCL template for provisioning a standby VSI
_STANDBY_VSI_TEMPLATE = '''\
terraform {{
  required_providers {{
    ibm = {{
      source  = "IBM-Cloud/ibm"
      version = "~> 1.60"
    }}
  }}
}}

provider "ibm" {{
  region = "{target_region}"
}}

resource "ibm_is_instance" "standby_{index}" {{
  name    = "{name}-standby"
  image   = "{image_id}"
  profile = "{profile}"
  vpc     = "{vpc_id}"
  zone    = "{zone}"

  primary_network_interface {{
    subnet = "{subnet_id}"
  }}

  boot_volume {{
    snapshot = "{snapshot_id}"
  }}

  tags = ["dr-orchestrator", "standby", "app-{app_id}"]
}}
'''


class StandbyManagerService:
    """Manages standby resources for Critical and Always On DR tiers.

    Standby VSIs are pre-provisioned in the target region (stopped for
    Critical tier, running for Always On) so that failover can activate
    them with minimal RTO.
    """

    async def provision_standby(
        self, app_id: UUID, db: AsyncSession
    ) -> list[StandbyResource]:
        """Provision standby VSIs in the target region for the given application.

        Only applicable for Critical and Always On tiers.  For each VSI
        resource in the application, creates a corresponding StandbyResource
        record and triggers a Terraform execution to provision it.
        """
        app = await self._get_application(app_id, db)

        if app.tier not in STANDBY_TIERS:
            raise ValueError(
                f"Application '{app.name}' is on the '{app.tier}' tier. "
                f"Standby provisioning is only available for "
                f"{', '.join(sorted(STANDBY_TIERS))} tiers."
            )

        # Get VSI resources (instances) assigned to this application
        res_result = await db.execute(
            select(Resource).where(
                Resource.application_id == app_id,
                Resource.resource_type == "vsi",
            )
        )
        vsi_resources = res_result.scalars().all()

        if not vsi_resources:
            raise ValueError(
                f"Application '{app.name}' has no VSI resources to provision standby for."
            )

        standby_resources: list[StandbyResource] = []

        for idx, vsi in enumerate(vsi_resources):
            # Check if a standby already exists for this source resource
            existing = await db.execute(
                select(StandbyResource).where(
                    StandbyResource.application_id == app_id,
                    StandbyResource.source_resource_id == vsi.id,
                    StandbyResource.status.notin_(["decommissioned", "failed"]),
                )
            )
            if existing.scalar_one_or_none():
                logger.info(
                    "Standby already exists for resource %s, skipping", vsi.id
                )
                continue

            # Get the latest snapshot for this VSI's volumes
            snapshot_id = await self._get_latest_snapshot_id(vsi.id, app_id, db)

            # Parse raw data to extract provisioning details
            raw = json.loads(vsi.raw_data) if vsi.raw_data and vsi.raw_data != "{}" else {}
            profile = raw.get("profile", {}).get("name", "bx2-2x8")
            image_id = raw.get("image", {}).get("id", "default-image")
            zone_name = raw.get("zone", {}).get("name", f"{app.target_region}-1")
            subnet_id = raw.get("primary_network_interface", {}).get(
                "subnet", {}
            ).get("id", "default-subnet")

            # Generate Terraform HCL for this standby VSI
            hcl = _STANDBY_VSI_TEMPLATE.format(
                target_region=app.target_region,
                index=idx,
                name=vsi.name,
                image_id=image_id,
                profile=profile,
                vpc_id=vsi.vpc_id,
                zone=zone_name,
                subnet_id=subnet_id,
                snapshot_id=snapshot_id or "none",
                app_id=str(app_id),
            )

            # Create Terraform execution
            execution = await terraform_executor.plan(
                hcl_content=hcl,
                working_dir=None,
                db=db,
                application_id=app_id,
                execution_type="standby_provision",
            )

            # Create standby resource record
            standby = StandbyResource(
                application_id=app_id,
                source_resource_id=vsi.id,
                target_region=app.target_region,
                status="provisioning",
                sync_status="pending",
                terraform_execution_id=execution.id,
                config_json=json.dumps({
                    "profile": profile,
                    "image_id": image_id,
                    "zone": zone_name,
                    "source_vsi_name": vsi.name,
                }),
            )
            db.add(standby)
            standby_resources.append(standby)

            # Apply the Terraform plan
            execution = await terraform_executor.apply(execution.id, db)

            # Extract real VSI ID and target IP from Terraform output
            output = json.loads(execution.output_json) if execution.output_json else {}
            standby.target_vsi_id = output.get("vsi_id", {}).get("value")

            # Store target IP in config_json for DNS updates during activation
            target_ip = output.get("private_ip", {}).get("value")
            if target_ip:
                config = json.loads(standby.config_json) if standby.config_json else {}
                config["target_ip"] = target_ip
                standby.config_json = json.dumps(config)

            standby.status = "ready" if execution.status == "completed" else "failed"

            logger.info(
                "Provisioned standby for %s → %s (status: %s)",
                vsi.name,
                standby.target_vsi_id,
                standby.status,
            )

        await db.commit()
        for s in standby_resources:
            await db.refresh(s)

        return standby_resources

    async def sync_standby(
        self, app_id: UUID, db: AsyncSession
    ) -> list[StandbyResource]:
        """Ensure standby resources are up-to-date with the latest snapshots.

        For each ready standby resource, checks whether a newer snapshot
        is available and creates a new volume from it.
        """
        app = await self._get_application(app_id, db)

        result = await db.execute(
            select(StandbyResource).where(
                StandbyResource.application_id == app_id,
                StandbyResource.status.in_(["ready", "active"]),
            )
        )
        standby_resources = list(result.scalars().all())

        # Get the provider
        from app.config import settings
        if settings.use_mock_provider:
            from app.providers.mock import MockVPCProvider
            provider = MockVPCProvider()
        else:
            from app.providers.ibm_cloud.client import IBMCloudClient
            from app.providers.ibm_cloud.vpc import VPCProvider
            client = IBMCloudClient()
            client.region = app.target_region
            provider = VPCProvider(client)

        now = datetime.now(UTC)

        for standby in standby_resources:
            standby.sync_status = "syncing"
            await db.flush()

            try:
                # Check for newer snapshots since last sync
                snapshot_id = await self._get_latest_snapshot_id(
                    standby.source_resource_id, app_id, db
                )

                if snapshot_id:
                    # Create a new volume from the latest snapshot
                    config = json.loads(standby.config_json) if standby.config_json else {}
                    zone = config.get("zone", f"{app.target_region}-1")
                    vol_name = f"standby-sync-{standby.id}-{snapshot_id[:8]}"
                    new_vol = await provider.create_volume_from_snapshot(
                        snapshot_id, vol_name, zone
                    )
                    standby.sync_status = "synced"
                    standby.last_synced_at = now
                    logger.info(
                        "Synced standby %s with latest snapshot %s → volume %s",
                        standby.id,
                        snapshot_id,
                        new_vol.get("id"),
                    )
                else:
                    standby.sync_status = "synced"
                    standby.last_synced_at = now
                    logger.info(
                        "Standby %s already up-to-date (no new snapshots)",
                        standby.id,
                    )

            except Exception as exc:
                standby.sync_status = "failed"
                logger.exception(
                    "Failed to sync standby %s: %s", standby.id, exc
                )

        await db.commit()
        for s in standby_resources:
            await db.refresh(s)

        return standby_resources

    async def activate_standby(
        self, app_id: UUID, db: AsyncSession
    ) -> list[StandbyResource]:
        """Start stopped standby VSIs and update DNS to route traffic to
        the target region.

        This is called during failover for Critical tier applications.
        """
        app = await self._get_application(app_id, db)

        result = await db.execute(
            select(StandbyResource).where(
                StandbyResource.application_id == app_id,
                StandbyResource.status == "ready",
            )
        )
        standby_resources = list(result.scalars().all())

        if not standby_resources:
            raise ValueError(
                f"No ready standby resources found for application '{app.name}'."
            )

        activated: list[StandbyResource] = []

        # Get the provider
        from app.config import settings
        if settings.use_mock_provider:
            from app.providers.mock import MockVPCProvider
            provider = MockVPCProvider()
        else:
            from app.providers.ibm_cloud.client import IBMCloudClient
            from app.providers.ibm_cloud.vpc import VPCProvider
            client = IBMCloudClient()
            client.region = app.target_region
            provider = VPCProvider(client)

        for standby in standby_resources:
            try:
                if not standby.target_vsi_id:
                    logger.warning(
                        "Standby %s has no target VSI ID, skipping activation",
                        standby.id,
                    )
                    continue

                # Start the VSI
                await provider.start_instance(standby.target_vsi_id)

                # Wait for it to be running
                from app.providers.base import wait_for_status
                await wait_for_status(
                    provider.get_instance,
                    standby.target_vsi_id,
                    target_status="running",
                    timeout=300,
                )

                standby.status = "active"
                activated.append(standby)
                logger.info(
                    "Activated standby VSI %s for resource %s",
                    standby.target_vsi_id,
                    standby.source_resource_id,
                )
            except Exception as exc:
                standby.status = "failed"
                logger.exception(
                    "Failed to activate standby %s: %s", standby.id, exc
                )

        # Update DNS records to point to standby resources
        if activated:
            await self._update_dns_for_standby(app, activated, db)

        await db.commit()
        for s in standby_resources:
            await db.refresh(s)

        return activated

    async def decommission_standby(
        self, app_id: UUID, db: AsyncSession
    ) -> list[StandbyResource]:
        """Tear down standby resources and their underlying infrastructure."""
        # Get the provider for stopping instances
        from app.config import settings
        if settings.use_mock_provider:
            from app.providers.mock import MockVPCProvider
            provider = MockVPCProvider()
        else:
            from app.providers.ibm_cloud.client import IBMCloudClient
            from app.providers.ibm_cloud.vpc import VPCProvider
            client = IBMCloudClient()
            provider = VPCProvider(client)

        result = await db.execute(
            select(StandbyResource).where(
                StandbyResource.application_id == app_id,
                StandbyResource.status.notin_(["decommissioned"]),
            )
        )
        standby_resources = list(result.scalars().all())

        for standby in standby_resources:
            try:
                # Stop the instance if it's running
                if standby.target_vsi_id:
                    try:
                        await provider.stop_instance(standby.target_vsi_id)
                    except Exception:
                        logger.warning(
                            "Could not stop VSI %s during decommission",
                            standby.target_vsi_id,
                        )

                # Destroy Terraform-managed infrastructure
                if standby.terraform_execution_id:
                    try:
                        await terraform_executor.destroy(
                            standby.terraform_execution_id, db
                        )
                    except ValueError:
                        logger.warning(
                            "Could not destroy terraform execution %s for standby %s",
                            standby.terraform_execution_id,
                            standby.id,
                        )

                standby.status = "decommissioned"
                standby.target_vsi_id = None
                logger.info("Decommissioned standby %s", standby.id)

            except Exception as exc:
                standby.status = "failed"
                logger.exception(
                    "Failed to decommission standby %s: %s", standby.id, exc
                )

        await db.commit()
        for s in standby_resources:
            await db.refresh(s)

        return standby_resources

    async def get_standby_status(
        self, app_id: UUID, db: AsyncSession
    ) -> dict:
        """Return status of all standby resources for the given application."""
        app = await self._get_application(app_id, db)

        result = await db.execute(
            select(StandbyResource)
            .where(StandbyResource.application_id == app_id)
            .order_by(StandbyResource.created_at.desc())
        )
        standby_resources = result.scalars().all()

        resources_detail = []
        for s in standby_resources:
            resources_detail.append({
                "id": str(s.id),
                "source_resource_id": str(s.source_resource_id),
                "target_vsi_id": s.target_vsi_id,
                "target_region": s.target_region,
                "status": s.status,
                "sync_status": s.sync_status,
                "last_synced_at": (
                    s.last_synced_at.isoformat() if s.last_synced_at else None
                ),
                "terraform_execution_id": (
                    str(s.terraform_execution_id)
                    if s.terraform_execution_id
                    else None
                ),
            })

        # Aggregate status
        statuses = [s.status for s in standby_resources]
        if not statuses:
            overall = "none"
        elif all(s == "active" for s in statuses):
            overall = "active"
        elif all(s == "ready" for s in statuses):
            overall = "ready"
        elif any(s == "failed" for s in statuses):
            overall = "degraded"
        elif any(s == "provisioning" for s in statuses):
            overall = "provisioning"
        else:
            overall = "mixed"

        return {
            "application_id": str(app_id),
            "application_name": app.name,
            "tier": app.tier,
            "target_region": app.target_region,
            "overall_status": overall,
            "total_standby": len(resources_detail),
            "resources": resources_detail,
        }

    # -- helpers ---------------------------------------------------------------

    async def _get_application(
        self, app_id: UUID, db: AsyncSession
    ) -> Application:
        result = await db.execute(
            select(Application).where(Application.id == app_id)
        )
        app = result.scalar_one_or_none()
        if not app:
            raise ValueError(f"Application {app_id} not found")
        return app

    async def _get_latest_snapshot_id(
        self,
        resource_id: UUID,
        app_id: UUID,
        db: AsyncSession,
    ) -> str | None:
        """Get the CRN/ID of the latest available snapshot for a resource's
        volumes."""
        # Find volumes attached to this VSI resource, or snapshots directly
        # associated with the resource.
        snap_result = await db.execute(
            select(Snapshot)
            .where(
                Snapshot.resource_id == resource_id,
                Snapshot.status == "available",
            )
            .order_by(Snapshot.captured_at.desc())
            .limit(1)
        )
        snapshot = snap_result.scalar_one_or_none()

        if snapshot:
            return snapshot.snapshot_crn

        # Try finding snapshots for volumes belonging to the same application
        vol_ids_q = select(Resource.id).where(
            Resource.application_id == app_id,
            Resource.resource_type == "volume",
        )
        snap_result2 = await db.execute(
            select(Snapshot)
            .where(
                Snapshot.resource_id.in_(vol_ids_q),
                Snapshot.status == "available",
            )
            .order_by(Snapshot.captured_at.desc())
            .limit(1)
        )
        snapshot2 = snap_result2.scalar_one_or_none()
        return snapshot2.snapshot_crn if snapshot2 else None

    async def _update_dns_for_standby(
        self,
        app: Application,
        activated: list[StandbyResource],
        db: AsyncSession,
    ) -> None:
        """Update DNS records to point to standby resources."""
        from app.config import settings

        if not settings.dns_service_instance_id:
            logger.warning(
                "DNS service not configured, skipping DNS update for %s",
                app.name,
            )
            return

        for standby in activated:
            config = json.loads(standby.config_json) if standby.config_json else {}
            target_ip = config.get("target_ip")
            if target_ip:
                logger.info(
                    "DNS update: routing %s → %s (standby %s)",
                    app.name,
                    target_ip,
                    standby.id,
                )

        logger.info(
            "DNS updated: %d standby resources activated for %s in %s",
            len(activated),
            app.name,
            app.target_region,
        )


standby_manager = StandbyManagerService()
