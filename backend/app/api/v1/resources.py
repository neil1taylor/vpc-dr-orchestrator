from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.resource import Resource
from app.schemas.common import PaginatedResponse
from app.schemas.resource import ResourceResponse

router = APIRouter(prefix="/resources", tags=["resources"])


@router.get("", response_model=PaginatedResponse)
async def list_resources(
    page: int = 1,
    page_size: int = 20,
    region: str | None = None,
    resource_type: str | None = None,
    vpc_id: str | None = None,
    account_id: UUID | None = None,
    application_id: UUID | None = None,
    unassigned: bool = False,
    db: AsyncSession = Depends(get_db),
):
    query = select(Resource)
    count_query = select(func.count(Resource.id))

    if region:
        query = query.where(Resource.region == region)
        count_query = count_query.where(Resource.region == region)
    if resource_type:
        query = query.where(Resource.resource_type == resource_type)
        count_query = count_query.where(Resource.resource_type == resource_type)
    if vpc_id:
        query = query.where(Resource.vpc_id == vpc_id)
        count_query = count_query.where(Resource.vpc_id == vpc_id)
    if account_id:
        query = query.where(Resource.account_id == account_id)
        count_query = count_query.where(Resource.account_id == account_id)
    if application_id:
        query = query.where(Resource.application_id == application_id)
        count_query = count_query.where(Resource.application_id == application_id)
    if unassigned:
        query = query.where(Resource.application_id.is_(None))
        count_query = count_query.where(Resource.application_id.is_(None))

    total_result = await db.execute(count_query)
    total = total_result.scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(Resource.name).offset(offset).limit(page_size)
    )
    resources = result.scalars().all()

    return PaginatedResponse(
        items=[ResourceResponse.model_validate(r) for r in resources],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{resource_id}", response_model=ResourceResponse)
async def get_resource(
    resource_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Resource).where(Resource.id == resource_id))
    resource = result.scalar_one_or_none()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")
    return resource
