"""Notifications API — inbox for in-app Lot Sale / workflow alerts."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.models.notification import Notification
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix='/notifications', tags=['Notificações'])


class NotificationResponse(BaseModel):
    id: UUID
    title: str
    body: str
    channel: str
    entity_type: str | None = None
    entity_id: UUID | None = None
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime
    metadata: dict | None = Field(default=None, validation_alias='metadata_json')

    model_config = {'from_attributes': True, 'populate_by_name': True}


@router.get('', response_model=PaginatedResponse[NotificationResponse])
async def list_notifications(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    unread_only: bool = False,
    entity_id: UUID | None = None,
    auth=Depends(require_permission(PermissionCode.NOTIFICATIONS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    query = select(Notification).where(
        Notification.deleted_at.is_(None),
        Notification.user_id == auth.user.id,
    )
    if unread_only:
        query = query.where(Notification.is_read.is_(False))
    if entity_id:
        query = query.where(Notification.entity_id == entity_id)
    query = query.order_by(Notification.created_at.desc())
    total = (
        await db.execute(select(func.count()).select_from(query.subquery()))
    ).scalar_one()
    rows = (await db.execute(query.offset(skip).limit(limit))).scalars().all()
    return PaginatedResponse(
        items=[
            NotificationResponse(
                id=n.id,
                title=n.title,
                body=n.body,
                channel=n.channel,
                entity_type=n.entity_type,
                entity_id=n.entity_id,
                is_read=n.is_read,
                read_at=n.read_at,
                created_at=n.created_at,
                metadata=n.metadata_json,
            )
            for n in rows
        ],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.post('/{notification_id}/read', response_model=NotificationResponse)
async def mark_notification_read(
    notification_id: UUID,
    auth=Depends(require_permission(PermissionCode.NOTIFICATIONS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    from fastapi import HTTPException, status

    n = await db.get(Notification, notification_id)
    if not n or n.deleted_at is not None or n.user_id != auth.user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Notificação não encontrada')
    n.is_read = True
    n.read_at = datetime.now(UTC)
    await db.flush()
    return NotificationResponse(
        id=n.id,
        title=n.title,
        body=n.body,
        channel=n.channel,
        entity_type=n.entity_type,
        entity_id=n.entity_id,
        is_read=n.is_read,
        read_at=n.read_at,
        created_at=n.created_at,
        metadata=n.metadata_json,
    )
