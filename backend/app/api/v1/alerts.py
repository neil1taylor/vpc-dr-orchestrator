from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.alert import AlertAcknowledge, AlertResponse
from app.services.alerting import AlertingService

router = APIRouter(prefix="/alerts", tags=["alerts"])
alerting_service = AlertingService()


@router.get("", response_model=list[AlertResponse])
async def list_alerts(
    status: str | None = None,
    severity: str | None = None,
    application_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
):
    alerts = await alerting_service.list_alerts(
        db, status=status, severity=severity, application_id=application_id
    )
    return alerts


@router.post("/{alert_id}/acknowledge", response_model=AlertResponse)
async def acknowledge_alert(
    alert_id: UUID,
    payload: AlertAcknowledge,
    db: AsyncSession = Depends(get_db),
):
    alert = await alerting_service.acknowledge_alert(alert_id, payload.user_id, db)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    return alert


@router.post("/{alert_id}/resolve", response_model=AlertResponse)
async def resolve_alert(alert_id: UUID, db: AsyncSession = Depends(get_db)):
    alert = await alerting_service.resolve_alert(alert_id, db)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    return alert


@router.post("/check-rpo", response_model=list[AlertResponse])
async def check_rpo_compliance(db: AsyncSession = Depends(get_db)):
    alerts = await alerting_service.check_rpo_compliance(db)
    return alerts
