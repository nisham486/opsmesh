"""AI Operations Agent REST API routes."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.models import User, WorkflowExecution
from app.schemas.schemas import AgentAnalysisResult, AgentAnalyzeRequest, AgentRecommendRequest
from app.services.ai_agent import run_ai_operations_agent

router = APIRouter(prefix="/api/agent", tags=["AI Operations Agent"])


@router.post("/analyze", response_model=AgentAnalysisResult)
async def analyze_request(
    payload: AgentAnalyzeRequest,
    _: User = Depends(get_current_user),
):
    return await run_ai_operations_agent(
        request_text=payload.request_text,
        source=payload.source,
        metadata=payload.metadata,
    )


@router.post("/recommend", response_model=AgentAnalysisResult)
async def recommend_actions(
    payload: AgentRecommendRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    context = dict(payload.context)
    req_text = payload.request_text or ""
    if payload.execution_id:
        ex = (
            (await db.execute(select(WorkflowExecution).where(WorkflowExecution.id == payload.execution_id)))
            .scalars()
            .first()
        )
        if ex:
            context.update(ex.input_payload or {})
            req_text = req_text or str(
                (ex.input_payload or {}).get("request_text")
                or f"Recommend next action for workflow '{ex.workflow_name}' in status '{ex.status}'"
            )
    if not req_text:
        req_text = f"Recommend operational action for context: {context}"

    return await run_ai_operations_agent(
        request_text=req_text,
        source="recommendation_engine",
        metadata=context,
    )
