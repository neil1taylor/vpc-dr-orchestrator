"""Discovery endpoints — scan VPC resources and suggest groupings."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.account import Account
from app.models.resource import Resource
from app.schemas.discovery import DiscoveryScanRequest, DiscoveryScanResponse
from app.services.ai_assist import AIAssist
from app.services.discovery import DiscoveryService, discovery_service

router = APIRouter(prefix="/discovery", tags=["discovery"])
ai_assist = AIAssist()


@router.post("/scan", response_model=DiscoveryScanResponse)
async def start_scan(
    payload: DiscoveryScanRequest,
    db: AsyncSession = Depends(get_db),
):
    # Validate account exists
    result = await db.execute(select(Account).where(Account.id == payload.account_id))
    account = result.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    state = await discovery_service.start_scan(
        account_id=payload.account_id,
        region=payload.region,
        vpc_id=payload.vpc_id,
        db=db,
    )
    return DiscoveryScanResponse(
        scan_id=state.scan_id,
        status=state.status,
        account_id=state.account_id,
        resources_found=state.resources_found,
        resources=state.resources,
    )


@router.get("/scan/{scan_id}", response_model=DiscoveryScanResponse)
async def get_scan_status(scan_id: str):
    state = await discovery_service.get_scan(scan_id)
    if not state:
        raise HTTPException(status_code=404, detail="Scan not found")
    return DiscoveryScanResponse(
        scan_id=state.scan_id,
        status=state.status,
        account_id=state.account_id,
        resources_found=state.resources_found,
        resources=state.resources,
    )


@router.post("/suggest-groupings")
async def suggest_groupings(
    account_id: UUID | None = None,
    region: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Suggest application groupings using AI-assisted heuristics."""
    stmt = select(Resource)
    if account_id:
        stmt = stmt.where(Resource.account_id == account_id)
    if region:
        stmt = stmt.where(Resource.region == region)
    # Only unassigned resources
    stmt = stmt.where(Resource.application_id.is_(None))

    result = await db.execute(stmt)
    resources = result.scalars().all()

    if not resources:
        return {"suggestions": [], "message": "No unassigned resources found"}

    resource_dicts = [
        {
            "id": str(r.id),
            "crn": r.crn,
            "name": r.name,
            "resource_type": r.resource_type,
            "region": r.region,
            "vpc_id": r.vpc_id,
            "status": r.status,
            "raw_data": r.raw_data,
        }
        for r in resources
    ]

    suggestions = await ai_assist.suggest_application_grouping(resource_dicts)
    workloads = DiscoveryService.detect_workloads(resource_dicts)

    return {
        "suggestions": suggestions,
        "workloads": workloads,
        "total_resources": len(resource_dicts),
    }
