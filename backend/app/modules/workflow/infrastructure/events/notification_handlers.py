"""
Handlers de eventos de workflow — ponto de extensão para notificações.

Quando o módulo de notificações for implementado, registar handlers aqui
ou consumir a tabela workflow_event_log de forma assíncrona.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.workflow.domain.events import DomainEvent


async def handle_workflow_event(db: AsyncSession, event: DomainEvent) -> None:
    """Placeholder — sem efeitos colaterais até o módulo de notificações existir."""
    _ = db, event
