from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.recovery import (
    RecoveryListResponse,
    RecoveryRequest,
    RecoveryResponse,
    TimelineEntry,
    TimelineResponse,
)
from app.services.failback import failback_controller
from app.services.failover import failover_controller
from app.services.timeline import timeline_service

router = APIRouter(prefix="/recovery", tags=["recovery"])


@router.post("", response_model=RecoveryResponse, status_code=201)
async def initiate_recovery(
    payload: RecoveryRequest, db: AsyncSession = Depends(get_db)
):
    try:
        event = await failover_controller.initiate_failover(
            application_id=payload.application_id,
            event_type=payload.event_type,
            target_region=payload.target_region,
            initiated_by=payload.initiated_by,
            db=db,
        )
    except ValueError:
        raise HTTPException(status_code=404, detail="Application not found")

    return RecoveryResponse(
        id=event.id,
        application_id=event.application_id,
        event_type=event.event_type,
        status=event.status,
        progress_pct=event.progress_pct,
        narrative=event.narrative,
        error_message=event.error_message,
        created_at=event.created_at.isoformat() if event.created_at else None,
    )


@router.get("", response_model=RecoveryListResponse)
async def list_recovery_events(
    application_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
):
    events = await failover_controller.list_events(
        db, application_id=application_id
    )
    return RecoveryListResponse(
        items=[
            RecoveryResponse(
                id=e.id,
                application_id=e.application_id,
                event_type=e.event_type,
                status=e.status,
                progress_pct=e.progress_pct,
                narrative=e.narrative,
                error_message=e.error_message,
                created_at=e.created_at.isoformat() if e.created_at else None,
            )
            for e in events
        ],
        total=len(events),
    )


@router.get("/{app_id}/timeline", response_model=TimelineResponse)
async def get_recovery_timeline(
    app_id: UUID, db: AsyncSession = Depends(get_db)
):
    entries = await timeline_service.get_timeline(app_id, db)
    return TimelineResponse(
        items=[TimelineEntry(**e) for e in entries],
        total=len(entries),
    )


@router.get("/{event_id}", response_model=RecoveryResponse)
async def get_recovery_status(event_id: UUID, db: AsyncSession = Depends(get_db)):
    event = await failover_controller.get_status(event_id, db)
    if not event:
        raise HTTPException(status_code=404, detail="Recovery event not found")
    return RecoveryResponse(
        id=event.id,
        application_id=event.application_id,
        event_type=event.event_type,
        status=event.status,
        progress_pct=event.progress_pct,
        narrative=event.narrative,
        error_message=event.error_message,
        created_at=event.created_at.isoformat() if event.created_at else None,
    )


@router.post("/{event_id}/confirm")
async def confirm_recovery_step(event_id: UUID):
    result = await failover_controller.confirm_step(str(event_id))
    return result


@router.post("/{event_id}/cancel")
async def cancel_recovery(event_id: UUID, db: AsyncSession = Depends(get_db)):
    event = await failover_controller.cancel(str(event_id), db)
    if not event:
        raise HTTPException(status_code=404, detail="Recovery event not found")
    return RecoveryResponse(
        id=event.id,
        application_id=event.application_id,
        event_type=event.event_type,
        status=event.status,
        progress_pct=event.progress_pct,
        narrative=event.narrative,
        error_message=event.error_message,
        created_at=event.created_at.isoformat() if event.created_at else None,
    )


@router.post("/{event_id}/failback/initiate")
async def initiate_failback(
    event_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Initiate a failback workflow from a completed failover event.

    The event_id must refer to a completed failover RecoveryEvent.
    A new failback RecoveryEvent will be created and executed in the background.
    """
    try:
        event = await failback_controller.initiate_failback(
            source_event_id=event_id,
            db=db,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return RecoveryResponse(
        id=event.id,
        application_id=event.application_id,
        event_type=event.event_type,
        status=event.status,
        progress_pct=event.progress_pct,
        narrative=event.narrative,
        error_message=event.error_message,
        created_at=event.created_at.isoformat() if event.created_at else None,
    )


@router.post("/{event_id}/failback/confirm")
async def confirm_failback_step(event_id: UUID):
    """Confirm a gated failback step (e.g. dns_cutback) to allow it to proceed."""
    result = await failback_controller.confirm_step(str(event_id))
    return result


@router.post("/{event_id}/failback/cancel")
async def cancel_failback(
    event_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Cancel a running failback workflow."""
    event = await failback_controller.cancel(str(event_id), db)
    if not event:
        raise HTTPException(status_code=404, detail="Failback event not found")
    return RecoveryResponse(
        id=event.id,
        application_id=event.application_id,
        event_type=event.event_type,
        status=event.status,
        progress_pct=event.progress_pct,
        narrative=event.narrative,
        error_message=event.error_message,
        created_at=event.created_at.isoformat() if event.created_at else None,
    )


@router.get("/{event_id}/failback/status")
async def get_failback_status(
    event_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get detailed failback workflow status with step-by-step progress."""
    try:
        status = await failback_controller.get_failback_status(event_id, db)
    except ValueError:
        raise HTTPException(status_code=404, detail="Failback event not found")

    return status
