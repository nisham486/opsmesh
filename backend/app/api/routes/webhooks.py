"""Webhook Event Center routes: signature verification, idempotency, and workflow triggers."""
import hashlib
import json
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.security import verify_hmac_signature
from app.models.models import Integration, SystemAlert, User, WebhookEvent, Workflow, WorkflowExecution
from app.schemas.schemas import WebhookEventResponse
from app.services.orchestrator import run_workflow_execution

router = APIRouter(prefix="/api/webhooks", tags=["Webhooks"])


@router.get("/events", response_model=List[WebhookEventResponse])
async def list_webhook_events(
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = (
        (await db.execute(select(WebhookEvent).order_by(WebhookEvent.received_at.desc()).limit(limit)))
        .scalars()
        .all()
    )
    return [WebhookEventResponse.model_validate(r) for r in rows]


@router.post("/{integration_slug}", response_model=WebhookEventResponse, status_code=status.HTTP_202_ACCEPTED)
async def receive_webhook(
    integration_slug: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    x_idempotency_key: Optional[str] = Header(default=None, alias="X-Idempotency-Key"),
    x_opsmesh_signature: Optional[str] = Header(default=None, alias="X-OpsMesh-Signature"),
):
    raw_body = await request.body()
    try:
        payload: Dict[str, Any] = json.loads(raw_body.decode("utf-8")) if raw_body else {}
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON webhook payload.")

    idem_key = x_idempotency_key or payload.get("idempotency_key") or hashlib.sha256(
        f"{integration_slug}:{raw_body.decode('utf-8', errors='ignore')}".encode("utf-8")
    ).hexdigest()[:32]

    # Duplicate / Idempotency check
    existing = (
        (await db.execute(select(WebhookEvent).where(WebhookEvent.idempotency_key == idem_key)))
        .scalars()
        .first()
    )
    if existing:
        return WebhookEventResponse(
            id=existing.id,
            integration_slug=existing.integration_slug,
            idempotency_key=existing.idempotency_key,
            event_type=existing.event_type,
            signature_valid=existing.signature_valid,
            payload=existing.payload,
            delivery_status="duplicate",
            execution_id=existing.execution_id,
            error_message="Duplicate event suppressed via idempotency key.",
            received_at=existing.received_at,
        )

    integration = (
        (await db.execute(select(Integration).where(Integration.slug == integration_slug)))
        .scalars()
        .first()
    )

    signature_valid: Optional[bool] = None
    if integration and integration.webhook_secret and x_opsmesh_signature is not None:
        signature_valid = verify_hmac_signature(raw_body, integration.webhook_secret, x_opsmesh_signature)
        if not signature_valid:
            ev = WebhookEvent(
                integration_slug=integration_slug,
                idempotency_key=idem_key,
                event_type=str(payload.get("event_type", "webhook.event")),
                signature_valid=False,
                payload=payload,
                delivery_status="signature_invalid",
                error_message="HMAC signature verification failed.",
            )
            db.add(ev)
            db.add(
                SystemAlert(
                    severity="warning",
                    source=f"webhook:{integration_slug}",
                    title="Invalid Webhook Signature",
                    message=f"Rejected webhook for {integration_slug} with invalid HMAC signature.",
                )
            )
            await db.commit()
            await db.refresh(ev)
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid webhook signature.")
    elif x_opsmesh_signature and integration and integration.webhook_secret:
        signature_valid = verify_hmac_signature(raw_body, integration.webhook_secret, x_opsmesh_signature)

    event_type = str(payload.get("event_type", "customer.request"))
    ev = WebhookEvent(
        integration_slug=integration_slug,
        idempotency_key=idem_key,
        event_type=event_type,
        signature_valid=signature_valid,
        payload=payload,
        delivery_status="received",
    )
    db.add(ev)
    await db.flush()

    # Find matching active webhook workflow (or specific workflow_id if passed)
    workflow: Optional[Workflow] = None
    if payload.get("workflow_id"):
        workflow = (
            (await db.execute(select(Workflow).where(Workflow.id == payload["workflow_id"])))
            .scalars()
            .first()
        )
    if not workflow:
        workflow = (
            (
                await db.execute(
                    select(Workflow).where(Workflow.is_active.is_(True), Workflow.trigger_type == "webhook")
                )
            )
            .scalars()
            .first()
        )

    if workflow:
        execution = WorkflowExecution(
            workflow_id=workflow.id,
            workflow_name=workflow.name,
            trigger_source=f"webhook:{integration_slug}",
            status="pending",
            input_payload=payload,
            context_state=dict(payload),
        )
        db.add(execution)
        await db.flush()
        ev.execution_id = execution.id
        ev.delivery_status = "processed"
        await db.commit()
        await run_workflow_execution(db, execution.id)
    else:
        ev.delivery_status = "processed"
        await db.commit()

    await db.refresh(ev)
    return WebhookEventResponse.model_validate(ev)
