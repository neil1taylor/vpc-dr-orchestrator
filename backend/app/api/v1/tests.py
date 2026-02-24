"""DR Test endpoints — run sandbox DR tests, view history, manage schedules."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.application import Application
from app.models.recovery import RecoveryEvent
from app.schemas.dr_test import DRTestResponse, TestScheduleCreate, TestScheduleResponse
from app.schemas.recovery import RecoveryResponse
from app.services.test_manager import test_manager

router = APIRouter(prefix="/tests", tags=["tests"])


@router.post("/{application_id}/run", response_model=DRTestResponse)
async def run_dr_test(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Run a sandbox DR test for an application.

    Provisions an isolated sandbox VPC, restores snapshots, starts instances,
    validates health, and tears down.  Returns immediately with a pending test
    record; the workflow runs in the background.
    """
    # Verify application exists first
    result = await db.execute(
        select(Application).where(Application.id == application_id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Application not found")

    try:
        dr_test = await test_manager.run_sandbox_test(application_id, db)
        return DRTestResponse.model_validate(dr_test)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{application_id}/history", response_model=list[DRTestResponse])
async def get_test_history(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get DR test history for an application."""
    tests = await test_manager.list_tests(application_id, db)
    return [DRTestResponse.model_validate(t) for t in tests]


@router.get("/{application_id}/tests/{test_id}", response_model=DRTestResponse)
async def get_test_detail(
    application_id: UUID,
    test_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get details for a specific DR test."""
    dr_test = await test_manager.get_test(test_id, db)
    if not dr_test or dr_test.application_id != application_id:
        raise HTTPException(status_code=404, detail="Test not found")
    return DRTestResponse.model_validate(dr_test)


@router.post("/{application_id}/tests/{test_id}/cancel", response_model=DRTestResponse)
async def cancel_dr_test(
    application_id: UUID,
    test_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Cancel a running DR test."""
    dr_test = await test_manager.cancel_test(test_id, db)
    if not dr_test or dr_test.application_id != application_id:
        raise HTTPException(status_code=404, detail="Test not found")
    return DRTestResponse.model_validate(dr_test)


@router.post(
    "/{application_id}/schedules",
    response_model=TestScheduleResponse,
    status_code=201,
)
async def create_test_schedule(
    application_id: UUID,
    body: TestScheduleCreate,
    db: AsyncSession = Depends(get_db),
):
    """Create a recurring test schedule for an application."""
    # Verify application exists
    result = await db.execute(
        select(Application).where(Application.id == application_id)
    )
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    schedule = await test_manager.schedule_test(
        application_id=application_id,
        schedule_type=body.schedule_type,
        test_type=body.test_type,
        db=db,
    )
    return TestScheduleResponse.model_validate(schedule)


@router.get("/{application_id}/schedules", response_model=list[TestScheduleResponse])
async def list_test_schedules(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """List all test schedules for an application."""
    schedules = await test_manager.list_schedules(application_id, db)
    return [TestScheduleResponse.model_validate(s) for s in schedules]


@router.get(
    "/{application_id}/recovery-history", response_model=list[RecoveryResponse]
)
async def get_recovery_test_history(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get legacy recovery event test history for an application.

    Returns test-type recovery events from the RecoveryEvent table for
    backwards compatibility.
    """
    result = await db.execute(
        select(RecoveryEvent)
        .where(
            RecoveryEvent.application_id == application_id,
            RecoveryEvent.event_type == "test",
        )
        .order_by(RecoveryEvent.created_at.desc())
    )
    events = result.scalars().all()
    return [RecoveryResponse.model_validate(e) for e in events]
