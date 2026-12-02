"""Workflow DAG Orchestration Engine with conditional branching, timeouts, retries, and human-in-the-loop approvals."""
import asyncio
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.models import (
    ApprovalRequest,
    ExecutionStep,
    Integration,
    SystemAlert,
    Workflow,
    WorkflowConnection,
    WorkflowExecution,
    WorkflowNode,
)
from app.services.ai_agent import run_ai_operations_agent
from app.services.connectors import execute_connector_action


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _evaluate_condition(config: Dict[str, Any], context: Dict[str, Any]) -> bool:
    """Safely evaluate a condition node against execution context without arbitrary eval()."""
    field = str(config.get("field", "amount"))
    operator = str(config.get("operator", ">="))
    expected = config.get("value", 100)

    # Support nested dot lookup (e.g. "entities.amount" or flat lookup)
    actual: Any = context
    for part in field.split("."):
        if isinstance(actual, dict) and part in actual:
            actual = actual[part]
        else:
            actual = context.get(field)
            break

    if actual is None:
        return False

    try:
        if operator in (">=", ">", "<=", "<"):
            a_num = float(actual)
            e_num = float(expected)
            if operator == ">=":
                return a_num >= e_num
            if operator == ">":
                return a_num > e_num
            if operator == "<=":
                return a_num <= e_num
            return a_num < e_num
        if operator == "==":
            return str(actual).lower() == str(expected).lower()
        if operator == "!=":
            return str(actual).lower() != str(expected).lower()
        if operator == "contains":
            return str(expected).lower() in str(actual).lower()
    except (ValueError, TypeError):
        return False
    return False


async def _find_integration(db: AsyncSession, category_or_slug: Optional[str]) -> Optional[Integration]:
    if not category_or_slug:
        return None
    res = await db.execute(
        select(Integration).where(
            (Integration.slug == category_or_slug) | (Integration.category == category_or_slug)
        )
    )
    return res.scalars().first()


async def _execute_single_node(
    db: AsyncSession,
    node: WorkflowNode,
    context: Dict[str, Any],
) -> Dict[str, Any]:
    """Execute one workflow node and return its output dictionary."""
    cfg = node.config or {}
    ntype = node.node_type

    if ntype == "trigger":
        return {"triggered": True, "payload_keys": list(context.keys())}

    if ntype == "ai_classification":
        req_text = str(
            context.get("request_text")
            or context.get("message")
            or context.get("description")
            or f"Process operational event: {context}"
        )
        analysis = await run_ai_operations_agent(
            request_text=req_text,
            source=str(context.get("trigger_source", "workflow")),
            metadata=context,
        )
        result_dict = analysis.model_dump()
        context["ai_analysis"] = result_dict
        context["intent"] = analysis.intent
        context["risk_level"] = analysis.risk_level
        if analysis.entities.amount is not None:
            context.setdefault("amount", analysis.entities.amount)
        if analysis.entities.customer_email:
            context.setdefault("customer_email", analysis.entities.customer_email)
        if analysis.entities.order_id:
            context.setdefault("order_id", analysis.entities.order_id)
        if analysis.entities.sku:
            context.setdefault("sku", analysis.entities.sku)
        return result_dict

    if ntype in ("database_lookup", "api_request"):
        if context.get("simulate_failure") or cfg.get("simulate_failure"):
            if not context.get("_retry_recovered"):
                raise RuntimeError(f"Simulated downstream error at node '{node.label}' ({node.node_key}).")
        category = str(cfg.get("integration_category") or cfg.get("category") or "crm")
        action = str(cfg.get("action") or ("lookup" if ntype == "database_lookup" else "execute"))
        integration = await _find_integration(db, cfg.get("integration_slug") or category)
        res = await execute_connector_action(category=category, action=action, payload=context, integration=integration)
        context[f"node_{node.node_key}"] = res
        if isinstance(res.get("record"), dict):
            for k, v in res["record"].items():
                context.setdefault(k, v)
        return res

    if ntype == "condition":
        passed = _evaluate_condition(cfg, context)
        context[f"condition_{node.node_key}"] = passed
        return {
            "condition_met": passed,
            "branch": "true" if passed else "false",
            "field": cfg.get("field", "amount"),
            "operator": cfg.get("operator", ">="),
            "value": cfg.get("value", 100),
        }

    if ntype == "data_transformation":
        mapping = cfg.get("mapping", {})
        transformed = dict(context)
        if isinstance(mapping, dict):
            for out_key, src_key in mapping.items():
                if src_key in context:
                    transformed[out_key] = context[src_key]
        transformed["transformed_at"] = _utcnow().isoformat()
        context.update(transformed)
        return {"transformed_fields": list(mapping.keys()) if isinstance(mapping, dict) else [], "summary": "Context transformed"}

    if ntype == "notification":
        integration = await _find_integration(db, cfg.get("integration_slug") or "email")
        res = await execute_connector_action(
            category="email",
            action="send_email",
            payload={
                "customer_email": context.get("customer_email", "ops@opsmesh.local"),
                "subject": cfg.get("subject", f"OpsMesh Notification: {node.label}"),
                "body": context,
            },
            integration=integration,
        )
        return res

    if ntype == "end":
        return {"completed": True, "final_intent": context.get("intent"), "status": "done"}

    return {"node_type": ntype, "status": "ok"}


async def run_workflow_execution(
    db: AsyncSession,
    execution_id: str,
    resume_from_node_key: Optional[str] = None,
) -> WorkflowExecution:
    """Run or resume a workflow execution end-to-end."""
    res = await db.execute(
        select(WorkflowExecution)
        .options(selectinload(WorkflowExecution.steps))
        .where(WorkflowExecution.id == execution_id)
    )
    execution = res.scalars().first()
    if not execution:
        raise ValueError(f"Execution {execution_id} not found.")

    wf_res = await db.execute(
        select(Workflow)
        .options(selectinload(Workflow.nodes), selectinload(Workflow.connections))
        .where(Workflow.id == execution.workflow_id)
    )
    workflow = wf_res.scalars().first()
    if not workflow:
        raise ValueError(f"Workflow {execution.workflow_id} not found.")

    execution.status = "running"
    await db.commit()

    nodes_by_key: Dict[str, WorkflowNode] = {n.node_key: n for n in workflow.nodes}
    adj: Dict[str, List[WorkflowConnection]] = {}
    incoming_count: Dict[str, int] = {n.node_key: 0 for n in workflow.nodes}
    for conn in workflow.connections:
        adj.setdefault(conn.source_node_key, []).append(conn)
        if conn.target_node_key in incoming_count:
            incoming_count[conn.target_node_key] += 1

    # Determine starting node
    current_key: Optional[str] = None
    if resume_from_node_key:
        # Advance past the approved node
        next_edges = adj.get(resume_from_node_key, [])
        current_key = next_edges[0].target_node_key if next_edges else None
    else:
        triggers = [n.node_key for n in workflow.nodes if n.node_type == "trigger"]
        if triggers:
            current_key = triggers[0]
        else:
            roots = [k for k, deg in incoming_count.items() if deg == 0]
            current_key = roots[0] if roots else (workflow.nodes[0].node_key if workflow.nodes else None)

    context: Dict[str, Any] = dict(execution.context_state or execution.input_payload or {})
    context.setdefault("trigger_source", execution.trigger_source)
    if execution.retry_count > 0:
        context["_retry_recovered"] = True

    step_order = len(execution.steps) + 1
    visited = set()
    overall_start = time.perf_counter()

    try:
        while current_key and current_key in nodes_by_key:
            if current_key in visited:
                break
            visited.add(current_key)
            node = nodes_by_key[current_key]

            # Handle human approval gate
            if node.node_type == "approval":
                step = ExecutionStep(
                    execution_id=execution.id,
                    node_key=node.node_key,
                    node_type=node.node_type,
                    node_label=node.label,
                    step_order=step_order,
                    status="waiting_approval",
                    input_data=dict(context),
                    output_data={"awaiting_human_decision": True},
                    started_at=_utcnow(),
                )
                db.add(step)

                approval = ApprovalRequest(
                    execution_id=execution.id,
                    workflow_id=workflow.id,
                    workflow_name=workflow.name,
                    node_key=node.node_key,
                    action_summary=(node.config or {}).get(
                        "action_summary", f"Approve '{node.label}' for {workflow.name}"
                    ),
                    risk_level=str(context.get("risk_level", (node.config or {}).get("risk_level", "high"))),
                    context_data={
                        k: v for k, v in context.items() if k not in ("ai_analysis",)
                    },
                    ai_recommendation=context.get("ai_analysis"),
                    status="pending",
                )
                db.add(approval)
                execution.status = "waiting_approval"
                execution.context_state = context
                await db.commit()
                await db.refresh(execution)
                return execution

            # Execute non-approval node with retries and timeout
            step_start = time.perf_counter()
            step = ExecutionStep(
                execution_id=execution.id,
                node_key=node.node_key,
                node_type=node.node_type,
                node_label=node.label,
                step_order=step_order,
                status="running",
                input_data=dict(context),
                started_at=_utcnow(),
            )
            db.add(step)
            await db.flush()

            last_err: Optional[Exception] = None
            output_data: Optional[Dict[str, Any]] = None
            max_attempts = max(1, (workflow.max_retries if execution.retry_count == 0 else 1))
            for attempt in range(max_attempts):
                try:
                    output_data = await asyncio.wait_for(
                        _execute_single_node(db, node, context),
                        timeout=float(workflow.timeout_seconds),
                    )
                    last_err = None
                    break
                except Exception as exc:
                    last_err = exc
                    if attempt < max_attempts - 1:
                        await asyncio.sleep(0.05)

            step_duration = int((time.perf_counter() - step_start) * 1000)
            step.duration_ms = step_duration
            step.completed_at = _utcnow()

            if last_err is not None:
                step.status = "failed"
                step.error_message = str(last_err)
                execution.status = "failed"
                execution.error_message = str(last_err)
                execution.context_state = context
                execution.completed_at = _utcnow()
                execution.duration_ms = int((time.perf_counter() - overall_start) * 1000)
                db.add(
                    SystemAlert(
                        severity="error",
                        source=f"workflow:{workflow.name}",
                        title=f"Workflow Execution Failed at '{node.label}'",
                        message=str(last_err),
                    )
                )
                await db.commit()
                await db.refresh(execution)
                return execution

            step.status = "completed"
            step.output_data = output_data or {}
            step_order += 1

            # Determine next node
            outgoing = adj.get(node.node_key, [])
            if not outgoing:
                current_key = None
            elif node.node_type == "condition":
                branch = (output_data or {}).get("branch", "true")
                matched = [e for e in outgoing if (e.condition_label or "").lower() == branch]
                current_key = matched[0].target_node_key if matched else outgoing[0].target_node_key
            else:
                current_key = outgoing[0].target_node_key

        execution.status = "completed"
        execution.context_state = context
        execution.output_payload = {
            "summary": "Workflow completed successfully",
            "intent": context.get("intent"),
            "risk_level": context.get("risk_level"),
            "steps_executed": step_order - 1,
        }
        execution.completed_at = _utcnow()
        execution.duration_ms = int((time.perf_counter() - overall_start) * 1000)
        await db.commit()
        await db.refresh(execution)
        return execution

    except Exception as exc:
        execution.status = "failed"
        execution.error_message = str(exc)
        execution.completed_at = _utcnow()
        execution.duration_ms = int((time.perf_counter() - overall_start) * 1000)
        await db.commit()
        await db.refresh(execution)
        return execution
