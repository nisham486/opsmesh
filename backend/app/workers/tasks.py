"""Celery background tasks for asynchronous workflow execution and retries."""
import asyncio
from app.core.database import AsyncSessionLocal
from app.services.orchestrator import run_workflow_execution
from app.workers.celery_app import celery_app


async def _run_async_execution(execution_id: str, resume_from_node_key: str | None = None) -> str:
    async with AsyncSessionLocal() as db:
        execution = await run_workflow_execution(
            db, execution_id=execution_id, resume_from_node_key=resume_from_node_key
        )
        return execution.status


@celery_app.task(name="opsmesh.execute_workflow")
def execute_workflow_task(execution_id: str, resume_from_node_key: str | None = None) -> dict:
    """Execute or resume a workflow execution asynchronously via Celery."""
    status = asyncio.run(_run_async_execution(execution_id, resume_from_node_key))
    return {"execution_id": execution_id, "status": status}
