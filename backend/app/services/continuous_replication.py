"""Continuous replication service for the Always On (Continuous) DR tier.

Manages near-zero RPO replication streams (database streaming, file sync,
or block-level mirroring) between source and target environments, coordinating
with DR Agents deployed in the VPCs.
"""

import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.continuous_replication import ContinuousReplication

logger = logging.getLogger(__name__)


class ContinuousReplicationService:
    """Orchestrates continuous replication lifecycle for the Always On tier."""

    # -- Setup -----------------------------------------------------------------

    async def setup_replication(
        self,
        app_id: uuid.UUID,
        replication_type: str,
        source_config: str,
        target_config: str,
        db: AsyncSession,
        agent_id: uuid.UUID | None = None,
    ) -> ContinuousReplication:
        """Create a new continuous replication configuration.

        Parameters
        ----------
        app_id:
            Application to protect.
        replication_type:
            One of ``"db_streaming"``, ``"file_sync"``, or ``"block_mirror"``.
        source_config:
            JSON string describing the source endpoint configuration.
        target_config:
            JSON string describing the target endpoint configuration.
        db:
            Async database session.
        agent_id:
            Optional DR Agent responsible for this replication stream.

        Returns
        -------
        ContinuousReplication
            The newly created replication record in ``initializing`` status.

        Raises
        ------
        ValueError
            If ``replication_type`` is not a valid option.
        """
        valid_types = {"db_streaming", "file_sync", "block_mirror"}
        if replication_type not in valid_types:
            raise ValueError(
                f"Invalid replication_type '{replication_type}'. "
                f"Must be one of: {', '.join(sorted(valid_types))}"
            )

        replication = ContinuousReplication(
            application_id=app_id,
            replication_type=replication_type,
            source_config=source_config,
            target_config=target_config,
            status="initializing",
            agent_id=agent_id,
        )
        db.add(replication)
        await db.commit()
        await db.refresh(replication)

        logger.info(
            "Continuous replication %s created for application %s (type=%s)",
            replication.id,
            app_id,
            replication_type,
        )
        return replication

    # -- Lifecycle -------------------------------------------------------------

    async def start_replication(
        self,
        replication_id: uuid.UUID,
        db: AsyncSession,
    ) -> ContinuousReplication:
        """Signal the DR Agent to start a replication stream.

        Transitions the replication from ``initializing`` or ``stopped``
        to ``active``.

        Parameters
        ----------
        replication_id:
            Internal UUID of the replication record.
        db:
            Async database session.

        Returns
        -------
        ContinuousReplication
            The updated replication record.

        Raises
        ------
        ValueError
            If the replication is not found or is in a non-startable state.
        """
        replication = await self._get_replication(replication_id, db)

        if replication.status not in ("initializing", "stopped", "failed"):
            raise ValueError(
                f"Cannot start replication {replication_id} — "
                f"current status is '{replication.status}'"
            )

        replication.status = "active"
        replication.lag_seconds = 0.0
        replication.lag_bytes = 0

        await db.commit()
        await db.refresh(replication)

        logger.info(
            "Continuous replication %s started (type=%s)",
            replication_id,
            replication.replication_type,
        )
        return replication

    async def stop_replication(
        self,
        replication_id: uuid.UUID,
        db: AsyncSession,
    ) -> ContinuousReplication:
        """Stop a running replication stream.

        Parameters
        ----------
        replication_id:
            Internal UUID of the replication record.
        db:
            Async database session.

        Returns
        -------
        ContinuousReplication
            The updated replication record.

        Raises
        ------
        ValueError
            If the replication is not found or already stopped.
        """
        replication = await self._get_replication(replication_id, db)

        if replication.status == "stopped":
            raise ValueError(
                f"Replication {replication_id} is already stopped"
            )

        replication.status = "stopped"

        await db.commit()
        await db.refresh(replication)

        logger.info("Continuous replication %s stopped", replication_id)
        return replication

    # -- Lag monitoring --------------------------------------------------------

    async def get_lag(
        self,
        replication_id: uuid.UUID,
        db: AsyncSession,
    ) -> dict:
        """Get the current replication lag for a stream.

        Parameters
        ----------
        replication_id:
            Internal UUID of the replication record.
        db:
            Async database session.

        Returns
        -------
        dict
            Current lag metrics and status.
        """
        replication = await self._get_replication(replication_id, db)

        return {
            "replication_id": str(replication.id),
            "status": replication.status,
            "replication_type": replication.replication_type,
            "lag_seconds": replication.lag_seconds,
            "lag_bytes": replication.lag_bytes,
            "updated_at": replication.updated_at.isoformat(),
        }

    async def update_lag(
        self,
        replication_id: uuid.UUID,
        lag_seconds: float,
        lag_bytes: int,
        db: AsyncSession,
    ) -> ContinuousReplication:
        """Update the lag metrics for a replication stream (called by agent heartbeat).

        Automatically transitions to ``lagging`` status if lag exceeds
        thresholds, or back to ``active`` if lag recovers.

        Parameters
        ----------
        replication_id:
            Internal UUID of the replication record.
        lag_seconds:
            Current replication lag in seconds.
        lag_bytes:
            Current replication lag in bytes.
        db:
            Async database session.

        Returns
        -------
        ContinuousReplication
            The updated replication record.
        """
        replication = await self._get_replication(replication_id, db)

        replication.lag_seconds = lag_seconds
        replication.lag_bytes = lag_bytes

        # Auto-transition based on lag thresholds
        # Lagging: > 60 seconds or > 100 MB
        lag_threshold_seconds = 60.0
        lag_threshold_bytes = 100 * 1024 * 1024  # 100 MB

        if replication.status == "active":
            if lag_seconds > lag_threshold_seconds or lag_bytes > lag_threshold_bytes:
                replication.status = "lagging"
                logger.warning(
                    "Replication %s is lagging: %.1fs / %d bytes",
                    replication_id,
                    lag_seconds,
                    lag_bytes,
                )
        elif replication.status == "lagging":
            if lag_seconds <= lag_threshold_seconds and lag_bytes <= lag_threshold_bytes:
                replication.status = "active"
                logger.info(
                    "Replication %s recovered from lagging state",
                    replication_id,
                )

        await db.commit()
        await db.refresh(replication)
        return replication

    # -- Status ----------------------------------------------------------------

    async def get_replication_status(
        self,
        app_id: uuid.UUID,
        db: AsyncSession,
    ) -> list[dict]:
        """Get the replication status for all streams belonging to an application.

        Parameters
        ----------
        app_id:
            Application UUID.
        db:
            Async database session.

        Returns
        -------
        list[dict]
            Status information for each replication stream.
        """
        result = await db.execute(
            select(ContinuousReplication)
            .where(ContinuousReplication.application_id == app_id)
            .order_by(ContinuousReplication.created_at.desc())
        )
        replications = result.scalars().all()

        return [
            {
                "replication_id": str(r.id),
                "application_id": str(r.application_id),
                "replication_type": r.replication_type,
                "status": r.status,
                "lag_seconds": r.lag_seconds,
                "lag_bytes": r.lag_bytes,
                "agent_id": str(r.agent_id) if r.agent_id else None,
                "created_at": r.created_at.isoformat(),
                "updated_at": r.updated_at.isoformat(),
            }
            for r in replications
        ]

    # -- Internal helpers ------------------------------------------------------

    async def _get_replication(
        self,
        replication_id: uuid.UUID,
        db: AsyncSession,
    ) -> ContinuousReplication:
        """Fetch a replication record or raise ValueError."""
        result = await db.execute(
            select(ContinuousReplication).where(
                ContinuousReplication.id == replication_id
            )
        )
        replication = result.scalar_one_or_none()
        if not replication:
            raise ValueError(f"Replication {replication_id} not found")
        return replication
