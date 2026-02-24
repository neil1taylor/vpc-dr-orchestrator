"""Tenant management API — CRUD, MSP hierarchy, and dashboard endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.tenant import (
    QuotaCheckResponse,
    TenantCreate,
    TenantResponse,
    TenantStatsResponse,
    TenantUpdate,
)
from app.services.msp_dashboard import MSPDashboardService
from app.services.tenant_manager import TenantManagerService

router = APIRouter(prefix="/tenants", tags=["tenants"])
tenant_manager = TenantManagerService()
msp_dashboard = MSPDashboardService()


@router.get("/dashboard")
async def get_msp_dashboard(
    parent_tenant_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get MSP dashboard overview with aggregate stats across child tenants."""
    tenant = await tenant_manager.get_tenant(parent_tenant_id, db)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    if tenant.tenant_type != "msp_parent":
        raise HTTPException(
            status_code=400,
            detail="Dashboard is only available for MSP parent tenants",
        )

    overview = await msp_dashboard.get_msp_overview(str(parent_tenant_id), db)
    return overview


@router.get("/dashboard/compare")
async def get_tenant_comparison(
    parent_tenant_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Compare metrics across child tenants of an MSP parent."""
    tenant = await tenant_manager.get_tenant(parent_tenant_id, db)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    if tenant.tenant_type != "msp_parent":
        raise HTTPException(
            status_code=400,
            detail="Comparison is only available for MSP parent tenants",
        )

    comparison = await msp_dashboard.get_tenant_comparison(str(parent_tenant_id), db)
    return comparison


@router.get("", response_model=list[TenantResponse])
async def list_tenants(
    parent_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
):
    """List tenants.

    If parent_id is provided, lists child tenants of that MSP parent.
    Otherwise lists all top-level tenants.
    """
    tenants = await tenant_manager.list_tenants(parent_id, db)
    return [TenantResponse.model_validate(t) for t in tenants]


@router.post("", response_model=TenantResponse, status_code=201)
async def create_tenant(
    payload: TenantCreate,
    db: AsyncSession = Depends(get_db),
):
    """Create a new tenant.

    For MSP child tenants, provide a parent_id referencing an msp_parent tenant.
    """
    try:
        tenant = await tenant_manager.create_tenant(
            name=payload.name,
            slug=payload.slug,
            tenant_type=payload.tenant_type,
            parent_id=payload.parent_id,
            db=db,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return TenantResponse.model_validate(tenant)


@router.get("/{tenant_id}", response_model=TenantResponse)
async def get_tenant(
    tenant_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get tenant details by ID."""
    tenant = await tenant_manager.get_tenant(tenant_id, db)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return TenantResponse.model_validate(tenant)


@router.patch("/{tenant_id}", response_model=TenantResponse)
async def update_tenant(
    tenant_id: UUID,
    payload: TenantUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update tenant settings and quotas."""
    tenant = await tenant_manager.update_tenant(
        tenant_id, payload.model_dump(exclude_unset=True), db
    )
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return TenantResponse.model_validate(tenant)


@router.post("/{tenant_id}/suspend", response_model=TenantResponse)
async def suspend_tenant(
    tenant_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Suspend a tenant, preventing API access."""
    tenant = await tenant_manager.suspend_tenant(tenant_id, db)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return TenantResponse.model_validate(tenant)


@router.get("/{tenant_id}/stats", response_model=TenantStatsResponse)
async def get_tenant_stats(
    tenant_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get resource counts for a tenant."""
    tenant = await tenant_manager.get_tenant(tenant_id, db)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    stats = await tenant_manager.get_tenant_stats(tenant_id, db)
    return TenantStatsResponse(**stats)


@router.get("/{tenant_id}/quota/{resource_type}", response_model=QuotaCheckResponse)
async def check_quota(
    tenant_id: UUID,
    resource_type: str,
    db: AsyncSession = Depends(get_db),
):
    """Check if a tenant can create more of a given resource type."""
    tenant = await tenant_manager.get_tenant(tenant_id, db)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    quota = await tenant_manager.check_quota(tenant_id, resource_type, db)
    return QuotaCheckResponse(**quota)
