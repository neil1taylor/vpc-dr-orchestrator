from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.replication import (
    CreateScheduleRequest,
    CreateScheduleResponse,
    ReplicationStatusResponse,
    SnapshotResponse,
    TakeSnapshotRequest,
)
from app.services.replication import ReplicationManager

router = APIRouter(prefix="/replication", tags=["replication"])
replication_manager = ReplicationManager()


@router.get("", response_model=list[ReplicationStatusResponse])
async def list_replication_status(db: AsyncSession = Depends(get_db)):
    statuses = await replication_manager.get_all_replication_status(db)
    return statuses


@router.get("/{app_id}", response_model=ReplicationStatusResponse)
async def get_replication_status(app_id: UUID, db: AsyncSession = Depends(get_db)):
    try:
        status = await replication_manager.get_replication_status(app_id, db)
    except ValueError:
        raise HTTPException(status_code=404, detail="Application not found")
    return status


@router.post("/schedules", response_model=CreateScheduleResponse)
async def create_schedule(
    payload: CreateScheduleRequest, db: AsyncSession = Depends(get_db)
):
    try:
        schedule = await replication_manager.create_schedule(
            payload.application_id, db
        )
    except ValueError:
        raise HTTPException(status_code=404, detail="Application not found")

    return CreateScheduleResponse(
        id=schedule.id,
        application_id=schedule.application_id,
        status=schedule.status,
        rpo_target_hours=schedule.rpo_target_hours,
        snapshot_interval_hours=schedule.snapshot_interval_hours,
        last_snapshot_at=(
            schedule.last_snapshot_at.isoformat()
            if schedule.last_snapshot_at
            else None
        ),
        next_snapshot_at=(
            schedule.next_snapshot_at.isoformat()
            if schedule.next_snapshot_at
            else None
        ),
        target_region=schedule.target_region,
    )


@router.post("/snapshots", response_model=list[SnapshotResponse])
async def take_snapshot(
    payload: TakeSnapshotRequest, db: AsyncSession = Depends(get_db)
):
    try:
        snapshots = await replication_manager.take_snapshot(
            payload.application_id, db
        )
    except ValueError:
        raise HTTPException(status_code=404, detail="Application not found")

    return [
        SnapshotResponse(
            id=s.id,
            resource_id=s.resource_id,
            snapshot_crn=s.snapshot_crn,
            status=s.status,
            region=s.region,
            size_gb=s.size_gb,
            captured_at=s.captured_at.isoformat() if s.captured_at else None,
            copied_to_region=s.copied_to_region,
        )
        for s in snapshots
    ]


@router.post("/{app_id}/copy-cross-region", response_model=list[SnapshotResponse])
async def copy_cross_region(app_id: UUID, db: AsyncSession = Depends(get_db)):
    try:
        copies = await replication_manager.copy_snapshots_cross_region(app_id, db)
    except ValueError:
        raise HTTPException(status_code=404, detail="Application not found")

    return [
        SnapshotResponse(
            id=s.id,
            resource_id=s.resource_id,
            snapshot_crn=s.snapshot_crn,
            status=s.status,
            region=s.region,
            size_gb=s.size_gb,
            captured_at=s.captured_at.isoformat() if s.captured_at else None,
            copied_to_region=s.copied_to_region,
        )
        for s in copies
    ]
