from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.application import Application
from app.models.resource import Resource
from app.schemas.application import (
    ApplicationCreate,
    ApplicationResponse,
    ApplicationUpdate,
    ResourceAssignRequest,
)
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.report import CostEstimate, TierCostComparison
from app.schemas.resource import ResourceResponse
from app.services.confidence import calculate_confidence
from app.services.cost import CostEstimator
from app.services.drift_detector import drift_detector
from app.services.standby_manager import standby_manager
from app.services.topology import TopologyCloner

router = APIRouter(prefix="/applications", tags=["applications"])
cost_estimator = CostEstimator()
topology_cloner = TopologyCloner()


@router.get("", response_model=PaginatedResponse)
async def list_applications(
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
):
    total_result = await db.execute(select(func.count(Application.id)))
    total = total_result.scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        select(Application).order_by(Application.created_at.desc()).offset(offset).limit(page_size)
    )
    apps = result.scalars().all()

    return PaginatedResponse(
        items=[ApplicationResponse.model_validate(a) for a in apps],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=ApplicationResponse, status_code=201)
async def create_application(
    payload: ApplicationCreate,
    db: AsyncSession = Depends(get_db),
):
    app = Application(**payload.model_dump())
    db.add(app)
    await db.commit()
    await db.refresh(app)
    return app


@router.get("/{application_id}", response_model=ApplicationResponse)
async def get_application(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Application).where(Application.id == application_id))
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    return app


@router.patch("/{application_id}", response_model=ApplicationResponse)
async def update_application(
    application_id: UUID,
    payload: ApplicationUpdate,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Application).where(Application.id == application_id))
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(app, key, value)

    await db.commit()
    await db.refresh(app)
    return app


@router.delete("/{application_id}", response_model=MessageResponse)
async def delete_application(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Application).where(Application.id == application_id))
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    await db.delete(app)
    await db.commit()
    return MessageResponse(message="Application deleted")


@router.post("/{application_id}/resources", response_model=list[ResourceResponse], status_code=200)
async def assign_resources(
    application_id: UUID,
    payload: ResourceAssignRequest,
    db: AsyncSession = Depends(get_db),
):
    # Validate application
    result = await db.execute(select(Application).where(Application.id == application_id))
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    # Load requested resources
    result = await db.execute(select(Resource).where(Resource.id.in_(payload.resource_ids)))
    resources = result.scalars().all()

    if len(resources) != len(payload.resource_ids):
        raise HTTPException(status_code=404, detail="One or more resources not found")

    # Validate all resources belong to the same account as the application
    for r in resources:
        if r.account_id != app.account_id:
            raise HTTPException(
                status_code=400,
                detail=f"Resource {r.id} belongs to a different account",
            )

    # Assign
    for r in resources:
        r.application_id = application_id

    await db.commit()

    # Recalculate confidence
    app.confidence_score = await calculate_confidence(application_id, db)
    await db.commit()
    await db.refresh(app)

    # Refresh resources for response
    for r in resources:
        await db.refresh(r)

    return [ResourceResponse.model_validate(r) for r in resources]


@router.delete("/{application_id}/resources/{resource_id}", response_model=MessageResponse)
async def unassign_resource(
    application_id: UUID,
    resource_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    # Validate application
    result = await db.execute(select(Application).where(Application.id == application_id))
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    # Find resource
    result = await db.execute(
        select(Resource).where(
            Resource.id == resource_id,
            Resource.application_id == application_id,
        )
    )
    resource = result.scalar_one_or_none()
    if not resource:
        raise HTTPException(
            status_code=404,
            detail="Resource not found or not assigned to this application",
        )

    resource.application_id = None
    await db.commit()

    # Recalculate confidence
    app.confidence_score = await calculate_confidence(application_id, db)
    await db.commit()

    return MessageResponse(message="Resource unassigned")


@router.get("/{application_id}/cost", response_model=CostEstimate)
async def get_application_cost(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get cost estimate for a specific application."""
    result = await db.execute(select(Application).where(Application.id == application_id))
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    estimate = await cost_estimator.estimate(application_id, db)
    return CostEstimate(**estimate)


@router.get("/{application_id}/cost/compare", response_model=list[TierCostComparison])
async def compare_tier_costs(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Compare cost estimates across all DR tiers."""
    result = await db.execute(select(Application).where(Application.id == application_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Application not found")

    comparisons = await cost_estimator.estimate_tier_comparison(application_id, db)
    return [TierCostComparison(**c) for c in comparisons]


@router.post("/{application_id}/clone-topology", response_model=dict)
async def clone_topology(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Generate and optionally apply Terraform to clone VPC topology to target region."""
    result = await db.execute(select(Application).where(Application.id == application_id))
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    topology_result = await topology_cloner.clone_topology(application_id, app.target_region, db)
    return topology_result


@router.get("/{application_id}/drift")
async def get_drift_status(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Check drift status for an application."""
    result = await db.execute(select(Application).where(Application.id == application_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Application not found")

    drift_result = await drift_detector.check_drift(application_id, db)
    return drift_result


@router.get("/{application_id}/drift/history")
async def get_drift_history(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get drift check history for an application."""
    history = await drift_detector.get_drift_history(application_id, db)
    return {
        "items": [
            {
                "id": str(d.id),
                "status": d.status,
                "drifts_found": d.drifts_found,
                "checked_at": (
                    d.checked_at.isoformat() if d.checked_at else None
                ),
                "created_at": (
                    d.created_at.isoformat() if d.created_at else None
                ),
            }
            for d in history
        ]
    }


@router.get("/{application_id}/standby")
async def get_standby_status(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get standby resource status for Critical/Always On tiers."""
    result = await db.execute(select(Application).where(Application.id == application_id))
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    status = await standby_manager.get_standby_status(application_id, db)
    return status


@router.post("/{application_id}/standby/provision")
async def provision_standby(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Provision standby resources for Critical/Always On tiers."""
    result = await db.execute(select(Application).where(Application.id == application_id))
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    if app.tier not in ("critical", "always_on"):
        raise HTTPException(
            status_code=400,
            detail="Standby provisioning requires Critical or Always On tier",
        )

    try:
        provision_result = await standby_manager.provision_standby(application_id, db)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return provision_result


@router.post("/{application_id}/standby/sync")
async def sync_standby(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Sync standby resources with the latest snapshots."""
    result = await db.execute(select(Application).where(Application.id == application_id))
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    try:
        sync_result = await standby_manager.sync_standby(application_id, db)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"status": "synced", "resources": len(sync_result)}


@router.post("/{application_id}/standby/activate")
async def activate_standby(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Activate standby resources (start VSIs and update DNS)."""
    result = await db.execute(select(Application).where(Application.id == application_id))
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    try:
        activate_result = await standby_manager.activate_standby(application_id, db)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"status": "activated", "resources": len(activate_result)}


@router.delete("/{application_id}/standby")
async def decommission_standby(
    application_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Decommission standby resources and tear down infrastructure."""
    result = await db.execute(select(Application).where(Application.id == application_id))
    app = result.scalar_one_or_none()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    try:
        decommission_result = await standby_manager.decommission_standby(application_id, db)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"status": "decommissioned", "resources": len(decommission_result)}
