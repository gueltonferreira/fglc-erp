"""Adaptador de notificações do Approval Engine."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.approvals import ApprovalRequest
from app.modules.approvals.constants import NotificationEvent
from app.modules.notifications.dispatcher import (
    NotificationChannel,
    NotificationDispatcher,
    NotificationMessage,
)

_EVENT_TITLES: dict[str, str] = {
    NotificationEvent.REQUEST_CREATED: 'Nova aprovação pendente',
    NotificationEvent.DECISION: 'Decisão de aprovação registada',
    NotificationEvent.APPROVED: 'Pedido de aprovação aprovado',
    NotificationEvent.REJECTED: 'Pedido de aprovação rejeitado',
    NotificationEvent.EXECUTED: 'Aprovação executada',
    NotificationEvent.CANCELLED: 'Pedido de aprovação cancelado',
    NotificationEvent.ESCALATED: 'Aprovação escalada (SLA)',
}


class NotificationAdapter:
    @staticmethod
    async def notify_event(
        db: AsyncSession,
        event: str,
        request: ApprovalRequest,
        recipient_ids: list[UUID] | set[UUID],
        *,
        extra_body: str | None = None,
    ) -> None:
        ids = {rid for rid in recipient_ids if rid}
        if not ids:
            return
        title = _EVENT_TITLES.get(event, 'Notificação de aprovação')
        body = (
            extra_body
            or f'{request.reference_number} — {request.operation_code} ({request.status})'
        )
        for user_id in ids:
            await NotificationDispatcher.send(
                db,
                NotificationMessage(
                    title=title,
                    body=body,
                    channel=NotificationChannel.IN_APP,
                    recipient_user_id=user_id,
                    entity_type='approval_request',
                    entity_id=request.id,
                    metadata={
                        'event': event,
                        'reference_number': request.reference_number,
                        'operation_code': request.operation_code,
                        'status': request.status,
                    },
                ),
            )
