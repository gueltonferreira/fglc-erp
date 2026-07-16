"""Módulo de notificações — in-app persistente; email/WhatsApp preparados."""

from __future__ import annotations

import enum
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification
from app.models.tenant import FGLC_TENANT_ID
from app.platform.tenancy.context import current_tenant_id

logger = logging.getLogger(__name__)


class NotificationChannel(str, enum.Enum):
    IN_APP = 'in_app'
    EMAIL = 'email'
    WHATSAPP = 'whatsapp'


@dataclass(slots=True)
class NotificationMessage:
    title: str
    body: str
    channel: NotificationChannel
    recipient_user_id: UUID | None = None
    recipient_email: str | None = None
    recipient_phone: str | None = None
    entity_type: str | None = None
    entity_id: UUID | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class NotificationDispatcher:
    @staticmethod
    async def send(db: AsyncSession, message: NotificationMessage) -> None:
        if message.channel == NotificationChannel.IN_APP:
            await NotificationDispatcher._store_in_app(db, message)
            return
        if message.channel == NotificationChannel.EMAIL:
            await NotificationDispatcher._queue_email(message)
            return
        if message.channel == NotificationChannel.WHATSAPP:
            await NotificationDispatcher._queue_whatsapp(message)

    @staticmethod
    async def _store_in_app(db: AsyncSession, message: NotificationMessage) -> None:
        if not message.recipient_user_id:
            logger.warning('in_app_notification skipped — no recipient_user_id title=%s', message.title)
            return
        tenant_id = current_tenant_id() or FGLC_TENANT_ID
        db.add(
            Notification(
                id=message.id,
                tenant_id=tenant_id,
                user_id=message.recipient_user_id,
                title=message.title[:200],
                body=message.body,
                channel=NotificationChannel.IN_APP.value,
                entity_type=message.entity_type,
                entity_id=message.entity_id,
                metadata_json=message.metadata or None,
                is_read=False,
            )
        )
        await db.flush()
        logger.info(
            'in_app_notification persisted user=%s title=%s entity=%s:%s',
            message.recipient_user_id,
            message.title,
            message.entity_type,
            message.entity_id,
        )

    @staticmethod
    async def _queue_email(message: NotificationMessage) -> None:
        logger.info(
            'email_notification_ready to=%s subject=%s',
            message.recipient_email,
            message.title,
        )

    @staticmethod
    async def _queue_whatsapp(message: NotificationMessage) -> None:
        logger.info(
            'whatsapp_notification_ready to=%s body=%s',
            message.recipient_phone,
            message.body[:80],
        )


async def notify_workflow_transition(
    db: AsyncSession,
    *,
    user_id: UUID | None,
    title: str,
    body: str,
    workflow_id: UUID,
) -> None:
    await NotificationDispatcher.send(
        db,
        NotificationMessage(
            title=title,
            body=body,
            channel=NotificationChannel.IN_APP,
            recipient_user_id=user_id,
            entity_type='workflow_instance',
            entity_id=workflow_id,
        ),
    )
