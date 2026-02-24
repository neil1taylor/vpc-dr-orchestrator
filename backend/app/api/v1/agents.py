from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.agent import AgentCommandRequest, AgentRegisterRequest, AgentResponse
from app.services.agent_manager import agent_manager

router = APIRouter(prefix="/agents", tags=["agents"])


@router.post("/register", response_model=AgentResponse, status_code=201)
async def register_agent(
    payload: AgentRegisterRequest, db: AsyncSession = Depends(get_db)
):
    agent = await agent_manager.register_agent(
        vsi_id=payload.vsi_id,
        region=payload.region,
        account_id=payload.account_id,
        capabilities=payload.capabilities,
        db=db,
    )
    return agent


@router.post("/{agent_id}/heartbeat", response_model=AgentResponse)
async def process_heartbeat(agent_id: UUID, db: AsyncSession = Depends(get_db)):
    agent = await agent_manager.process_heartbeat(agent_id, db)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return agent


@router.get("", response_model=list[AgentResponse])
async def list_agents(
    account_id: UUID | None = None, db: AsyncSession = Depends(get_db)
):
    agents = await agent_manager.list_agents(account_id, db)
    return agents


@router.get("/{agent_id}", response_model=AgentResponse)
async def get_agent(agent_id: UUID, db: AsyncSession = Depends(get_db)):
    agent = await agent_manager.get_agent(agent_id, db)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return agent


@router.post("/{agent_id}/command")
async def dispatch_command(
    agent_id: UUID,
    payload: AgentCommandRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await agent_manager.dispatch_command(
            agent_id=agent_id,
            command=payload.command,
            params=payload.params,
            db=db,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return result


@router.post("/{agent_id}/decommission", response_model=AgentResponse)
async def decommission_agent(agent_id: UUID, db: AsyncSession = Depends(get_db)):
    agent = await agent_manager.decommission_agent(agent_id, db)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return agent
