"""Workflow Builder & Execution trigger REST API routes."""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.models import User, Workflow, WorkflowConnection, WorkflowExecution, WorkflowNode
from app.schemas.schemas import (
    ExecutionResponse,
    WorkflowCreate,
    WorkflowExecuteRequest,
    WorkflowResponse,
    WorkflowUpdate,
)
from app.services.orchestrator import run_workflow_execution

router = APIRouter(prefix="/api/workflows", tags=["Workflows"])


async def _get_workflow_or_404(db: AsyncSession, workflow_id: str) -> Workflow:
    wf = (
        (
            await db.execute(
                select(Workflow)
                .options(selectinload(Workflow.nodes), selectinload(Workflow.connections))
                .where(Workflow.id == workflow_id)
            )
        )
        .scalars()
        .first()
    )
    if not wf:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found.")
    return wf


@router.get("", response_model=List[WorkflowResponse])
async def list_workflows(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = (
        (
            await db.execute(
                select(Workflow)
                .options(selectinload(Workflow.nodes), selectinload(Workflow.connections))
                .order_by(Workflow.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [WorkflowResponse.model_validate(w) for w in rows]


@router.post("", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def create_workflow(
    payload: WorkflowCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "operator")),
):
    wf = Workflow(
        name=payload.name,
        description=payload.description,
        trigger_type=payload.trigger_type,
        is_active=payload.is_active,
        timeout_seconds=payload.timeout_seconds,
        max_retries=payload.max_retries,
        created_by=current_user.id,
    )
    db.add(wf)
    await db.flush()

    for n in payload.nodes:
        db.add(
            WorkflowNode(
                workflow_id=wf.id,
                node_key=n.node_key,
                node_type=n.node_type,
                label=n.label,
                position_x=n.position_x,
                position_y=n.position_y,
                config=n.config,
            )
        )
    for c in payload.connections:
        db.add(
            WorkflowConnection(
                workflow_id=wf.id,
                edge_key=c.edge_key,
                source_node_key=c.source_node_key,
                target_node_key=c.target_node_key,
                condition_label=c.condition_label,
            )
        )
    await db.commit()
    wf = await _get_workflow_or_404(db, wf.id)
    return WorkflowResponse.model_validate(wf)


@router.get("/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(
    workflow_id: str,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    wf = await _get_workflow_or_404(db, workflow_id)
    return WorkflowResponse.model_validate(wf)


@router.put("/{workflow_id}", response_model=WorkflowResponse)
async def update_workflow(
    workflow_id: str,
    payload: WorkflowUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
):
    wf = await _get_workflow_or_404(db, workflow_id)

    if payload.name is not None:
        wf.name = payload.name
    if payload.description is not None:
        wf.description = payload.description
    if payload.trigger_type is not None:
        wf.trigger_type = payload.trigger_type
    if payload.is_active is not None:
        wf.is_active = payload.is_active
    if payload.timeout_seconds is not None:
        wf.timeout_seconds = payload.timeout_seconds
    if payload.max_retries is not None:
        wf.max_retries = payload.max_retries

    if payload.nodes is not None:
        wf.nodes.clear()
        await db.flush()
        for n in payload.nodes:
            wf.nodes.append(
                WorkflowNode(
                    workflow_id=wf.id,
                    node_key=n.node_key,
                    node_type=n.node_type,
                    label=n.label,
                    position_x=n.position_x,
                    position_y=n.position_y,
                    config=n.config,
                )
            )

    if payload.connections is not None:
        wf.connections.clear()
        await db.flush()
        for c in payload.connections:
            wf.connections.append(
                WorkflowConnection(
                    workflow_id=wf.id,
                    edge_key=c.edge_key,
                    source_node_key=c.source_node_key,
                    target_node_key=c.target_node_key,
                    condition_label=c.condition_label,
                )
            )

    wf.version += 1
    await db.commit()
    wf = await _get_workflow_or_404(db, wf.id)
    return WorkflowResponse.model_validate(wf)


@router.post("/{workflow_id}/execute", response_model=ExecutionResponse, status_code=status.HTTP_201_CREATED)
async def execute_workflow(
    workflow_id: str,
    payload: WorkflowExecuteRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
):
    wf = await _get_workflow_or_404(db, workflow_id)
    if not wf.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Workflow is inactive.")

    execution = WorkflowExecution(
        workflow_id=wf.id,
        workflow_name=wf.name,
        trigger_source=payload.trigger_source,
        status="pending",
        input_payload=payload.payload,
        context_state=dict(payload.payload),
    )
    db.add(execution)
    await db.commit()
    await db.refresh(execution)

    execution = await run_workflow_execution(db, execution.id)
    full_exec = (
        (
            await db.execute(
                select(WorkflowExecution)
                .options(selectinload(WorkflowExecution.steps))
                .where(WorkflowExecution.id == execution.id)
            )
        )
        .scalars()
        .first()
    )
    return ExecutionResponse.model_validate(full_exec)
