"""Settings endpoints — accounts, regions, and notification configuration."""

import json
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.account import Account
from app.schemas.settings import AccountConnection, AccountConnectionCreate, RegionResponse
from app.services.notifications import EmailNotificationService
from app.utils.crypto import encrypt_api_key

router = APIRouter(prefix="/settings", tags=["settings"])
email_service = EmailNotificationService()


@router.get("/accounts", response_model=list[AccountConnection])
async def list_accounts(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Account).order_by(Account.created_at.desc()))
    return result.scalars().all()


@router.post("/accounts", response_model=AccountConnection, status_code=201)
async def connect_account(
    payload: AccountConnectionCreate,
    db: AsyncSession = Depends(get_db),
):
    existing = await db.execute(
        select(Account).where(Account.ibm_cloud_account_id == payload.ibm_cloud_account_id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Account already connected")

    account = Account(
        name=payload.name,
        ibm_cloud_account_id=payload.ibm_cloud_account_id,
        encrypted_api_key=encrypt_api_key(payload.api_key),
    )
    db.add(account)
    await db.commit()
    await db.refresh(account)
    return account


@router.get("/regions", response_model=list[RegionResponse])
async def list_regions():
    return [
        RegionResponse(name="us-south", display_name="Dallas", status="available"),
        RegionResponse(name="us-east", display_name="Washington DC", status="available"),
        RegionResponse(name="eu-gb", display_name="London", status="available"),
        RegionResponse(name="eu-de", display_name="Frankfurt", status="available"),
        RegionResponse(name="jp-tok", display_name="Tokyo", status="available"),
        RegionResponse(name="au-syd", display_name="Sydney", status="available"),
    ]


# --- Notification Settings ---


class NotificationConfig(BaseModel):
    emails: list[str]


class TestEmailRequest(BaseModel):
    email: str


@router.get("/notifications/{account_id}", response_model=NotificationConfig)
async def get_notification_config(
    account_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Account).where(Account.id == account_id))
    account = result.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    try:
        emails = json.loads(account.notification_emails) if account.notification_emails else []
    except (json.JSONDecodeError, TypeError):
        emails = []

    return NotificationConfig(emails=emails)


@router.put("/notifications/{account_id}", response_model=NotificationConfig)
async def update_notification_config(
    account_id: UUID,
    payload: NotificationConfig,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Account).where(Account.id == account_id))
    account = result.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    account.notification_emails = json.dumps(payload.emails)
    await db.commit()
    await db.refresh(account)
    return payload


@router.post("/notifications/test")
async def send_test_email(payload: TestEmailRequest):
    """Send a test email to verify SMTP configuration."""
    sent = await email_service.send_test_email(payload.email)
    if sent:
        return {"status": "sent", "message": f"Test email sent to {payload.email}"}
    return {"status": "failed", "message": "Email sending failed — check SMTP configuration"}
