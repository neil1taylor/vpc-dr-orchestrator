"""Terraform execution API endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.terraform_execution import TerraformExecution
from app.schemas.terraform import (
    TerraformDestroyResponse,
    TerraformExecutionListResponse,
    TerraformExecutionResponse,
    TerraformExecutionSummary,
)
from app.services.terraform_executor import terraform_executor

router = APIRouter(prefix="/terraform", tags=["terraform"])


@router.get("/executions", response_model=TerraformExecutionListResponse)
async def list_executions(
    application_id: UUID | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """List Terraform executions with pagination.

    Optionally filter by ``application_id``.
    """
    # Build base query
    base_stmt = select(TerraformExecution)
    if application_id is not None:
        base_stmt = base_stmt.where(TerraformExecution.application_id == application_id)

    # Get total count
    count_stmt = select(func.count()).select_from(base_stmt.subquery())
    total_result = await db.execute(count_stmt)
    total = total_result.scalar() or 0

    # Get paginated results
    offset = (page - 1) * page_size
    items_stmt = (
        base_stmt.order_by(TerraformExecution.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    items_result = await db.execute(items_stmt)
    executions = list(items_result.scalars().all())

    return TerraformExecutionListResponse(
        items=[TerraformExecutionSummary.model_validate(e) for e in executions],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/executions/{execution_id}", response_model=TerraformExecutionResponse)
async def get_execution(
    execution_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get full details of a Terraform execution including plan, state, and output JSON."""
    execution = await terraform_executor.get_execution(execution_id, db)
    if not execution:
        raise HTTPException(status_code=404, detail="Terraform execution not found")
    return execution


@router.post(
    "/executions/{execution_id}/destroy",
    response_model=TerraformDestroyResponse,
)
async def destroy_execution(
    execution_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Trigger ``terraform destroy`` for a completed or failed execution.

    This will destroy all resources managed by the execution's Terraform state.
    """
    # Verify the execution exists first
    execution = await terraform_executor.get_execution(execution_id, db)
    if not execution:
        raise HTTPException(status_code=404, detail="Terraform execution not found")

    try:
        result = await terraform_executor.destroy(execution_id, db)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    message = (
        "Destroy completed successfully"
        if result.status == "completed"
        else f"Destroy finished with status: {result.status}"
    )
    if result.error_message:
        message = f"{message}. Error: {result.error_message}"

    return TerraformDestroyResponse(
        id=result.id,
        status=result.status,
        message=message,
    )
