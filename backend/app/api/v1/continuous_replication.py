"""API router for continuous replication (Always On / Continuous DR tier).

Provides endpoints to set up, start, stop, and monitor continuous replication
streams between source and target environments. Real DR Agent communication
is deferred to Phase 3; these endpoints manage DB state.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.continuous_replication import (
    ContinuousReplicationResponse,
    ContinuousReplicationStatusListResponse,
    ContinuousReplicationStatusResponse,
    ReplicationLagResponse,
    SetupContinuousReplicationRequest,
)
from app.services.continuous_replication import ContinuousReplicationService

router = APIRouter(prefix="/applications", tags=["continuous-replication"])

continuous_replication_service = ContinuousReplicationService()


@router.get(
    "/{application_id}/continuous-replication",
    response_model=ContinuousReplicationStatusListResponse,
)
async def get_replication_status(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get replication status for all continuous replication streams of an application."""
    statuses = await continuous_replication_service.get_replication_status(
        application_id, db
    )
    return ContinuousReplicationStatusListResponse(
        items=[ContinuousReplicationStatusResponse(**s) for s in statuses],
        total=len(statuses),
    )


@router.post(
    "/{application_id}/continuous-replication",
    response_model=ContinuousReplicationResponse,
    status_code=201,
)
async def setup_replication(
    application_id: UUID,
    payload: SetupContinuousReplicationRequest,
    db: AsyncSession = Depends(get_db),
):
    """Set up a new continuous replication stream for an application."""
    try:
        replication = await continuous_replication_service.setup_replication(
            app_id=application_id,
            replication_type=payload.replication_type,
            source_config=payload.source_config,
            target_config=payload.target_config,
            db=db,
            agent_id=payload.agent_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return ContinuousReplicationResponse.model_validate(replication)


@router.post(
    "/{application_id}/continuous-replication/{replication_id}/start",
    response_model=ContinuousReplicationResponse,
)
async def start_replication(
    application_id: UUID,
    replication_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Start a continuous replication stream.

    Transitions the replication from initializing/stopped/failed to active.
    """
    try:
        replication = await continuous_replication_service.start_replication(
            replication_id, db
        )
    except ValueError as e:
        detail = str(e)
        if "not found" in detail.lower():
            raise HTTPException(status_code=404, detail=detail)
        raise HTTPException(status_code=400, detail=detail)

    return ContinuousReplicationResponse.model_validate(replication)


@router.post(
    "/{application_id}/continuous-replication/{replication_id}/stop",
    response_model=ContinuousReplicationResponse,
)
async def stop_replication(
    application_id: UUID,
    replication_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Stop a running continuous replication stream."""
    try:
        replication = await continuous_replication_service.stop_replication(
            replication_id, db
        )
    except ValueError as e:
        detail = str(e)
        if "not found" in detail.lower():
            raise HTTPException(status_code=404, detail=detail)
        raise HTTPException(status_code=400, detail=detail)

    return ContinuousReplicationResponse.model_validate(replication)


@router.get(
    "/{application_id}/continuous-replication/{replication_id}/lag",
    response_model=ReplicationLagResponse,
)
async def get_lag(
    application_id: UUID,
    replication_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get current replication lag metrics for a stream."""
    try:
        lag_info = await continuous_replication_service.get_lag(
            replication_id, db
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    return ReplicationLagResponse(**lag_info)
