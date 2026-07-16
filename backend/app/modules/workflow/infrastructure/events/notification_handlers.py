"""Integração de notificações com eventos de workflow."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.workflow import WorkflowInstance
from app.modules.notifications.dispatcher import notify_workflow_transition
from app.modules.workflow.domain.events import DomainEvent, WorkflowStateChanged


async def handle_workflow_event(db: AsyncSession, event: DomainEvent) -> None:
    """Emite notificação in-app para transitions do workflow comercial.

    Recipients: actor who performed the transition AND the deal owner.
    Root cause of silent comercial inbox: notify only used event.user_id (often
    caixa/admin advancing), never the commercial owner who opened the sale.
    """
    if not isinstance(event, WorkflowStateChanged) or not event.aggregate_id:
        return

    recipients: set[UUID] = set()
    if event.user_id:
        recipients.add(event.user_id)

    instance = await db.get(WorkflowInstance, event.aggregate_id)
    if instance and instance.owner_id:
        recipients.add(instance.owner_id)

    if not recipients:
        return

    title = 'Actualização de negócio'
    if event.to_state == 'cancelled':
        title = 'Negócio cancelado'
        body = 'O negócio foi cancelado.'
        if event.observations:
            body = f'O negócio foi cancelado. Motivo: {event.observations}'
    else:
        body = f'O negócio avançou para o estado «{event.to_state}».'
    for user_id in recipients:
        await notify_workflow_transition(
            db,
            user_id=user_id,
            title=title,
            body=body,
            workflow_id=event.aggregate_id,
        )
