"""Workflow Execution History & Retry REST API routes."""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.models import User, WorkflowExecution
from app.schemas.schemas import ExecutionResponse
from app.services.orchestrator import run_workflow_execution

router = APIRouter(prefix="/api/executions", tags=["Executions"])


@router.get("", response_model=List[ExecutionResponse])
async def list_executions(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = (
        select(WorkflowExecution)
        .options(selectinload(WorkflowExecution.steps))
        .order_by(WorkflowExecution.started_at.desc())
        .limit(limit)
    )
    if status_filter:
        stmt = stmt.where(WorkflowExecution.status == status_filter)
    if search:
        stmt = stmt.where(WorkflowExecution.workflow_name.ilike(f"%{search}%"))

    rows = (await db.execute(stmt)).scalars().all()
    return [ExecutionResponse.model_validate(r) for r in rows]


@router.get("/{execution_id}", response_model=ExecutionResponse)
async def get_execution(
    execution_id: str,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    ex = (
        (
            await db.execute(
                select(WorkflowExecution)
                .options(selectinload(WorkflowExecution.steps))
                .where(WorkflowExecution.id == execution_id)
            )
        )
        .scalars()
        .first()
    )
    if not ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found.")
    return ExecutionResponse.model_validate(ex)


@router.post("/{execution_id}/retry", response_model=ExecutionResponse)
async def retry_execution(
    execution_id: str,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
):
    ex = (
        (
            await db.execute(
                select(WorkflowExecution)
                .options(selectinload(WorkflowExecution.steps))
                .where(WorkflowExecution.id == execution_id)
            )
        )
        .scalars()
        .first()
    )
    if not ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found.")
    if ex.status not in ("failed", "rejected"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Only failed or rejected executions can be retried (current status: {ex.status}).",
        )

    ex.retry_count += 1
    ex.error_message = None
    ex.completed_at = None
    ex.status = "pending"
    await db.commit()

    await run_workflow_execution(db, ex.id)
    refreshed = (
        (
            await db.execute(
                select(WorkflowExecution)
                .options(selectinload(WorkflowExecution.steps))
                .where(WorkflowExecution.id == ex.id)
            )
        )
        .scalars()
        .first()
    )
    return ExecutionResponse.model_validate(refreshed)
