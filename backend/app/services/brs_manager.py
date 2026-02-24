"""BRS manager — orchestrates IBM Cloud Backup and Recovery Service integration."""

import json
import logging
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.brs import BRSBackup, BRSConfig

logger = logging.getLogger(__name__)


class BRSManager:
    """Manages BRS configuration, policy lifecycle, backup listing,
    and granular restore operations for protected applications."""

    async def setup_brs(
        self,
        application_id: UUID,
        db: AsyncSession,
    ) -> BRSConfig:
        """Create a BRS configuration record for an application.

        If a configuration already exists for the application it is returned
        unchanged.  The connector and policy will be wired up in subsequent
        calls to ``configure_policy``.
        """
        # Validate application exists
        app_result = await db.execute(
            select(Application).where(Application.id == application_id)
        )
        app = app_result.scalar_one_or_none()
        if not app:
            raise ValueError(f"Application {application_id} not found")

        # Check for existing config
        existing = await db.execute(
            select(BRSConfig).where(BRSConfig.application_id == application_id)
        )
        config = existing.scalar_one_or_none()
        if config:
            logger.info(
                "BRS config already exists for application %s (config %s)",
                application_id,
                config.id,
            )
            return config

        config = BRSConfig(
            application_id=application_id,
            status="pending",
            config_json=json.dumps({
                "application_name": app.name,
                "source_region": app.source_region,
                "target_region": app.target_region,
                "tier": app.tier,
            }),
        )
        db.add(config)
        await db.commit()
        await db.refresh(config)
        logger.info(
            "Created BRS config %s for application %s", config.id, application_id
        )
        return config

    async def configure_policy(
        self,
        config_id: UUID,
        schedule: str,
        retention_days: int,
        db: AsyncSession,
    ) -> BRSConfig:
        """Attach a backup policy to an existing BRS configuration.

        Parameters
        ----------
        config_id:
            The BRS configuration to update.
        schedule:
            Cron-style schedule expression (e.g. ``"0 */4 * * *"``).
        retention_days:
            Number of days to retain backups.
        """
        result = await db.execute(
            select(BRSConfig).where(BRSConfig.id == config_id)
        )
        config = result.scalar_one_or_none()
        if not config:
            raise ValueError(f"BRS config {config_id} not found")

        # Update config with policy details
        existing_config = json.loads(config.config_json or "{}")
        existing_config["schedule"] = schedule
        existing_config["retention_days"] = retention_days
        config.config_json = json.dumps(existing_config)

        # In production this would call BRSProvider.create_policy and store
        # the returned policy_id.  For now we set a placeholder.
        config.policy_id = f"simulated-policy-{config_id}"
        config.status = "active"

        await db.commit()
        await db.refresh(config)
        logger.info(
            "Configured policy for BRS config %s (schedule=%s, retention=%dd)",
            config.id,
            schedule,
            retention_days,
        )
        return config

    async def list_backups(
        self,
        config_id: UUID,
        db: AsyncSession,
    ) -> list[BRSBackup]:
        """List all backups recorded for a BRS configuration."""
        result = await db.execute(
            select(BRSBackup)
            .where(BRSBackup.brs_config_id == config_id)
            .order_by(BRSBackup.created_at.desc())
        )
        return list(result.scalars().all())

    async def initiate_restore(
        self,
        backup_id: UUID,
        target_config: dict,
        db: AsyncSession,
    ) -> BRSBackup:
        """Initiate a granular restore from a BRS backup.

        In the current simulated mode the backup record is located and its
        status is updated to ``restoring``.  In production this will call
        ``BRSProvider.restore_backup`` and track the restore job.
        """
        result = await db.execute(
            select(BRSBackup).where(BRSBackup.id == backup_id)
        )
        backup = result.scalar_one_or_none()
        if not backup:
            raise ValueError(f"BRS backup {backup_id} not found")

        backup.status = "restoring"
        await db.commit()
        await db.refresh(backup)
        logger.info(
            "Initiated restore for backup %s (backup_id=%s) with target=%s",
            backup.id,
            backup.backup_id,
            target_config,
        )
        return backup

    async def get_status(
        self,
        application_id: UUID,
        db: AsyncSession,
    ) -> dict:
        """Return BRS protection status for an application."""
        # Validate application
        app_result = await db.execute(
            select(Application).where(Application.id == application_id)
        )
        app = app_result.scalar_one_or_none()
        if not app:
            raise ValueError(f"Application {application_id} not found")

        # Find BRS config
        config_result = await db.execute(
            select(BRSConfig).where(BRSConfig.application_id == application_id)
        )
        config = config_result.scalar_one_or_none()

        if not config:
            return {
                "application_id": str(application_id),
                "application_name": app.name,
                "brs_enabled": False,
                "status": "not_configured",
                "connector_id": None,
                "policy_id": None,
                "last_backup_at": None,
                "backup_count": 0,
            }

        # Count backups and find latest
        backup_result = await db.execute(
            select(BRSBackup)
            .where(BRSBackup.brs_config_id == config.id)
            .order_by(BRSBackup.completed_at.desc())
        )
        backups = list(backup_result.scalars().all())

        last_backup_at = None
        if backups and backups[0].completed_at:
            last_backup_at = backups[0].completed_at.isoformat()

        return {
            "application_id": str(application_id),
            "application_name": app.name,
            "brs_enabled": True,
            "status": config.status,
            "connector_id": config.connector_id,
            "policy_id": config.policy_id,
            "last_backup_at": last_backup_at,
            "backup_count": len(backups),
        }


brs_manager = BRSManager()
