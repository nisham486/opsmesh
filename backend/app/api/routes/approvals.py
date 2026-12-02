"""Human Approval Center REST API routes."""
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.models import ApprovalRequest, ExecutionStep, User, WorkflowExecution
from app.schemas.schemas import ApprovalDecisionRequest, ApprovalResponse
from app.services.orchestrator import run_workflow_execution

router = APIRouter(prefix="/api/approvals", tags=["Approvals"])


@router.get("", response_model=List[ApprovalResponse])
async def list_approvals(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(ApprovalRequest).order_by(ApprovalRequest.created_at.desc())
    if status_filter:
        stmt = stmt.where(ApprovalRequest.status == status_filter)
    rows = (await db.execute(stmt)).scalars().all()
    return [ApprovalResponse.model_validate(r) for r in rows]


@router.post("/{approval_id}/approve", response_model=ApprovalResponse)
async def approve_request(
    approval_id: str,
    payload: ApprovalDecisionRequest = ApprovalDecisionRequest(),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "operator")),
):
    approval = (
        (await db.execute(select(ApprovalRequest).where(ApprovalRequest.id == approval_id)))
        .scalars()
        .first()
    )
    if not approval:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found.")
    if approval.status != "pending":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Approval already decided.")

    now = datetime.now(timezone.utc)
    approval.status = "approved"
    approval.decided_by = current_user.email
    approval.decision_note = payload.note or "Approved via OpsMesh Approval Center"
    approval.decided_at = now

    # Mark waiting step as completed
    step = (
        (
            await db.execute(
                select(ExecutionStep).where(
                    ExecutionStep.execution_id == approval.execution_id,
                    ExecutionStep.node_key == approval.node_key,
                )
            )
        )
        .scalars()
        .first()
    )
    if step:
        step.status = "completed"
        step.output_data = {"approved_by": current_user.email, "note": approval.decision_note}
        step.completed_at = now

    await db.commit()

    # Resume workflow execution from the approved node
    await run_workflow_execution(db, approval.execution_id, resume_from_node_key=approval.node_key)
    await db.refresh(approval)
    return ApprovalResponse.model_validate(approval)


@router.post("/{approval_id}/reject", response_model=ApprovalResponse)
async def reject_request(
    approval_id: str,
    payload: ApprovalDecisionRequest = ApprovalDecisionRequest(),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "operator")),
):
    approval = (
        (await db.execute(select(ApprovalRequest).where(ApprovalRequest.id == approval_id)))
        .scalars()
        .first()
    )
    if not approval:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found.")
    if approval.status != "pending":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Approval already decided.")

    now = datetime.now(timezone.utc)
    approval.status = "rejected"
    approval.decided_by = current_user.email
    approval.decision_note = payload.note or "Rejected by operator"
    approval.decided_at = now

    step = (
        (
            await db.execute(
                select(ExecutionStep).where(
                    ExecutionStep.execution_id == approval.execution_id,
                    ExecutionStep.node_key == approval.node_key,
                )
            )
        )
        .scalars()
        .first()
    )
    if step:
        step.status = "failed"
        step.error_message = f"Rejected by {current_user.email}: {approval.decision_note}"
        step.completed_at = now

    ex = (
        (await db.execute(select(WorkflowExecution).where(WorkflowExecution.id == approval.execution_id)))
        .scalars()
        .first()
    )
    if ex:
        ex.status = "rejected"
        ex.error_message = f"Rejected at approval gate by {current_user.email}"
        ex.completed_at = now

    await db.commit()
    await db.refresh(approval)
    return ApprovalResponse.model_validate(approval)
