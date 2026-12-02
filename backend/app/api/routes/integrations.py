"""Integration Hub REST API routes."""
from datetime import datetime, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.core.security import decrypt_credentials, encrypt_credentials, mask_credentials
from app.models.models import Integration, SystemAlert, User
from app.schemas.schemas import (
    IntegrationCreate,
    IntegrationResponse,
    IntegrationTestResponse,
    IntegrationUpdate,
)
from app.services.connectors import test_integration_connection

router = APIRouter(prefix="/api/integrations", tags=["Integrations"])


def _serialize_integration(item: Integration) -> IntegrationResponse:
    creds = decrypt_credentials(item.encrypted_credentials)
    return IntegrationResponse(
        id=item.id,
        name=item.name,
        slug=item.slug,
        category=item.category,
        connector_mode=item.connector_mode,
        auth_type=item.auth_type,
        base_url=item.base_url,
        has_webhook_secret=bool(item.webhook_secret),
        masked_credentials=mask_credentials(creds),
        config=item.config or {},
        status=item.status,
        last_sync_at=item.last_sync_at,
        last_error=item.last_error,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


@router.get("", response_model=List[IntegrationResponse])
async def list_integrations(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = (await db.execute(select(Integration).order_by(Integration.created_at.asc()))).scalars().all()
    return [_serialize_integration(r) for r in rows]


@router.post("", response_model=IntegrationResponse, status_code=status.HTTP_201_CREATED)
async def create_integration(
    payload: IntegrationCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
):
    existing = (await db.execute(select(Integration).where(Integration.slug == payload.slug))).scalars().first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Integration slug '{payload.slug}' already exists.")

    item = Integration(
        name=payload.name,
        slug=payload.slug,
        category=payload.category,
        connector_mode=payload.connector_mode,
        auth_type=payload.auth_type,
        base_url=payload.base_url,
        webhook_secret=payload.webhook_secret,
        encrypted_credentials=encrypt_credentials(payload.credentials),
        config=payload.config,
        status="connected",
        last_sync_at=datetime.now(timezone.utc),
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)
    return _serialize_integration(item)


@router.put("/{integration_id}", response_model=IntegrationResponse)
async def update_integration(
    integration_id: str,
    payload: IntegrationUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
):
    item = (await db.execute(select(Integration).where(Integration.id == integration_id))).scalars().first()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Integration not found.")

    if payload.name is not None:
        item.name = payload.name
    if payload.connector_mode is not None:
        item.connector_mode = payload.connector_mode
    if payload.auth_type is not None:
        item.auth_type = payload.auth_type
    if payload.base_url is not None:
        item.base_url = payload.base_url
    if payload.webhook_secret is not None:
        item.webhook_secret = payload.webhook_secret
    if payload.credentials is not None:
        item.encrypted_credentials = encrypt_credentials(payload.credentials)
    if payload.config is not None:
        item.config = payload.config
    if payload.status is not None:
        item.status = payload.status
        if payload.status == "connected":
            item.last_sync_at = datetime.now(timezone.utc)
            item.last_error = None

    await db.commit()
    await db.refresh(item)
    return _serialize_integration(item)


@router.post("/{integration_id}/test", response_model=IntegrationTestResponse)
async def test_integration(
    integration_id: str,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "operator")),
):
    item = (await db.execute(select(Integration).where(Integration.id == integration_id))).scalars().first()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Integration not found.")

    result = await test_integration_connection(item)
    item.status = result["status"]
    if result["success"]:
        item.last_sync_at = datetime.now(timezone.utc)
        item.last_error = None
    else:
        item.last_error = result["message"]
        db.add(
            SystemAlert(
                severity="warning",
                source=f"integration:{item.slug}",
                title=f"Integration Test Failed: {item.name}",
                message=result["message"],
            )
        )
    await db.commit()

    return IntegrationTestResponse(
        integration_id=item.id,
        slug=item.slug,
        connector_mode=item.connector_mode,
        **result,
    )


@router.delete("/{integration_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_integration(
    integration_id: str,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    item = (await db.execute(select(Integration).where(Integration.id == integration_id))).scalars().first()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Integration not found.")
    await db.delete(item)
    await db.commit()
