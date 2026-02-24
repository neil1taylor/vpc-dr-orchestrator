"""Agent manager — DR Agent registration, heartbeat, and command dispatch."""

import json
import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dr_agent import DRAgent

logger = logging.getLogger(__name__)

HEARTBEAT_INTERVAL_SECONDS = 30
MISSED_HEARTBEATS_THRESHOLD = 3
OFFLINE_THRESHOLD_SECONDS = HEARTBEAT_INTERVAL_SECONDS * MISSED_HEARTBEATS_THRESHOLD


class AgentManager:
    """Manages DR Agent lifecycle: registration, heartbeats, commands."""

    async def register_agent(
        self,
        vsi_id: str,
        region: str,
        account_id: UUID,
        capabilities: list[str],
        db: AsyncSession,
    ) -> DRAgent:
        agent = DRAgent(
            vsi_id=vsi_id,
            region=region,
            account_id=account_id,
            status="registering",
            capabilities_json=json.dumps(capabilities),
        )
        db.add(agent)
        await db.commit()
        await db.refresh(agent)
        logger.info("Registered DR Agent %s (VSI %s) in %s", agent.id, vsi_id, region)
        return agent

    async def process_heartbeat(
        self, agent_id: UUID, db: AsyncSession
    ) -> DRAgent | None:
        result = await db.execute(select(DRAgent).where(DRAgent.id == agent_id))
        agent = result.scalar_one_or_none()
        if not agent:
            return None

        now = datetime.now(UTC)
        agent.last_heartbeat = now

        if agent.status == "registering":
            agent.status = "active"

        await db.commit()
        await db.refresh(agent)
        return agent

    async def get_agent(self, agent_id: UUID, db: AsyncSession) -> DRAgent | None:
        result = await db.execute(select(DRAgent).where(DRAgent.id == agent_id))
        return result.scalar_one_or_none()

    async def list_agents(
        self, account_id: UUID | None, db: AsyncSession
    ) -> list[DRAgent]:
        stmt = select(DRAgent).order_by(DRAgent.created_at.desc())
        if account_id:
            stmt = stmt.where(DRAgent.account_id == account_id)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def check_agent_health(self, db: AsyncSession) -> list[DRAgent]:
        """Mark agents as offline if they have missed 3 heartbeats (90s)."""
        now = datetime.now(UTC)
        threshold = now - timedelta(seconds=OFFLINE_THRESHOLD_SECONDS)

        result = await db.execute(
            select(DRAgent).where(
                DRAgent.status.in_(["active", "registering"]),
                DRAgent.last_heartbeat < threshold,
            )
        )
        stale_agents = list(result.scalars().all())

        for agent in stale_agents:
            agent.status = "offline"
            logger.warning(
                "DR Agent %s (VSI %s) marked offline — no heartbeat since %s",
                agent.id,
                agent.vsi_id,
                agent.last_heartbeat,
            )

        # Also mark registering agents that never sent a heartbeat
        result2 = await db.execute(
            select(DRAgent).where(
                DRAgent.status == "registering",
                DRAgent.last_heartbeat.is_(None),
                DRAgent.created_at < threshold,
            )
        )
        never_connected = list(result2.scalars().all())
        for agent in never_connected:
            agent.status = "offline"
            logger.warning(
                "DR Agent %s (VSI %s) marked offline — never connected",
                agent.id,
                agent.vsi_id,
            )

        all_offline = stale_agents + never_connected
        if all_offline:
            await db.commit()

        return all_offline

    async def dispatch_command(
        self,
        agent_id: UUID,
        command: str,
        params: dict,
        db: AsyncSession,
    ) -> dict:
        result = await db.execute(select(DRAgent).where(DRAgent.id == agent_id))
        agent = result.scalar_one_or_none()
        if not agent:
            raise ValueError(f"Agent {agent_id} not found")

        if agent.status != "active":
            raise ValueError(
                f"Agent {agent_id} is not active (status: {agent.status})"
            )

        logger.info(
            "Dispatching command '%s' to agent %s (VSI %s)",
            command,
            agent_id,
            agent.vsi_id,
        )

        # In production this will send the command via gRPC to the agent VSI.
        # For now, return an acknowledgement.
        return {
            "agent_id": str(agent_id),
            "command": command,
            "params": params,
            "status": "dispatched",
        }

    async def decommission_agent(
        self, agent_id: UUID, db: AsyncSession
    ) -> DRAgent | None:
        result = await db.execute(select(DRAgent).where(DRAgent.id == agent_id))
        agent = result.scalar_one_or_none()
        if not agent:
            return None

        agent.status = "decommissioned"
        await db.commit()
        await db.refresh(agent)
        logger.info("Decommissioned DR Agent %s (VSI %s)", agent.id, agent.vsi_id)
        return agent


agent_manager = AgentManager()
