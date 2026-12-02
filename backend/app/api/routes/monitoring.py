"""Monitoring & Observability REST API routes (100% real database metrics, never fabricated)."""
from collections import defaultdict
from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.models import (
    ApiLog,
    ApprovalRequest,
    Integration,
    SystemAlert,
    User,
    WorkflowExecution,
)
from app.schemas.schemas import ApiLogResponse, MonitoringMetricsResponse

router = APIRouter(prefix="/api/monitoring", tags=["Monitoring"])


@router.get("/metrics", response_model=MonitoringMetricsResponse)
async def get_monitoring_metrics(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    executions = (await db.execute(select(WorkflowExecution))).scalars().all()
    approvals = (await db.execute(select(ApprovalRequest).where(ApprovalRequest.status == "pending"))).scalars().all()
    integrations = (await db.execute(select(Integration))).scalars().all()
    api_logs = (await db.execute(select(ApiLog).order_by(ApiLog.created_at.desc()).limit(500))).scalars().all()
    alerts = (await db.execute(select(SystemAlert).order_by(SystemAlert.created_at.desc()).limit(10))).scalars().all()

    total_exec = len(executions)
    success_exec = sum(1 for e in executions if e.status == "completed")
    failed_exec = sum(1 for e in executions if e.status in ("failed", "rejected"))
    waiting_exec = sum(1 for e in executions if e.status == "waiting_approval")

    durations = [e.duration_ms for e in executions if e.duration_ms is not None]
    avg_duration = round(sum(durations) / len(durations), 2) if durations else 0.0

    api_vol = len(api_logs)
    api_errors = sum(1 for l in api_logs if l.status_code >= 400)
    api_err_rate = round((api_errors / api_vol) * 100, 2) if api_vol else 0.0
    avg_api_latency = round(sum(l.latency_ms for l in api_logs) / api_vol, 2) if api_vol else 0.0

    by_status: dict[str, int] = defaultdict(int)
    by_workflow: dict[str, dict] = {}
    timeline_buckets: dict[str, dict] = defaultdict(lambda: {"time": "", "completed": 0, "failed": 0, "waiting": 0})

    for e in executions:
        by_status[e.status] += 1
        wf_stat = by_workflow.setdefault(
            e.workflow_name,
            {"workflow_name": e.workflow_name, "total": 0, "completed": 0, "failed": 0, "avg_ms": 0, "_durations": []},
        )
        wf_stat["total"] += 1
        if e.status == "completed":
            wf_stat["completed"] += 1
        elif e.status in ("failed", "rejected"):
            wf_stat["failed"] += 1
        if e.duration_ms is not None:
            wf_stat["_durations"].append(e.duration_ms)

        bucket_key = e.started_at.strftime("%H:%M") if e.started_at else "now"
        b = timeline_buckets[bucket_key]
        b["time"] = bucket_key
        if e.status == "completed":
            b["completed"] += 1
        elif e.status in ("failed", "rejected"):
            b["failed"] += 1
        else:
            b["waiting"] += 1

    wf_analytics = []
    for w in by_workflow.values():
        d = w.pop("_durations")
        w["avg_ms"] = round(sum(d) / len(d), 1) if d else 0
        wf_analytics.append(w)

    return MonitoringMetricsResponse(
        total_executions=total_exec,
        successful_executions=success_exec,
        failed_executions=failed_exec,
        waiting_approval_executions=waiting_exec,
        pending_approvals=len(approvals),
        avg_execution_duration_ms=avg_duration,
        api_request_volume=api_vol,
        api_error_rate_pct=api_err_rate,
        avg_api_latency_ms=avg_api_latency,
        connected_integrations=sum(1 for i in integrations if i.status == "connected"),
        total_integrations=len(integrations),
        executions_by_status=dict(by_status),
        executions_timeline=list(timeline_buckets.values())[-12:],
        workflow_analytics=wf_analytics,
        recent_alerts=[
            {
                "id": a.id,
                "severity": a.severity,
                "source": a.source,
                "title": a.title,
                "message": a.message,
                "created_at": a.created_at.isoformat(),
            }
            for a in alerts
        ],
    )


@router.get("/logs", response_model=List[ApiLogResponse])
async def get_monitoring_logs(
    status_code_min: Optional[int] = Query(default=None),
    path_contains: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(ApiLog).order_by(ApiLog.created_at.desc()).limit(limit)
    if status_code_min is not None:
        stmt = stmt.where(ApiLog.status_code >= status_code_min)
    if path_contains:
        stmt = stmt.where(ApiLog.path.ilike(f"%{path_contains}%"))
    rows = (await db.execute(stmt)).scalars().all()
    return [ApiLogResponse.model_validate(r) for r in rows]
