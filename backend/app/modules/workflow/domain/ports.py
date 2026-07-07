from typing import Protocol
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.workflow import WorkflowInstance, WorkflowTransition
from app.modules.workflow.domain.events import DomainEvent
from app.modules.workflow.domain.value_objects import SubjectReference, TransitionPayload


class WorkflowRepositoryPort(Protocol):
    async def next_reference_number(
        self, db: AsyncSession, *, prefix: str, workflow_type: str
    ) -> str: ...

    async def get_by_id(self, db: AsyncSession, instance_id: UUID) -> WorkflowInstance | None: ...

    async def get_active_by_subject(
        self,
        db: AsyncSession,
        *,
        workflow_type: str,
        subject: SubjectReference,
        terminal_states: frozenset[str],
    ) -> WorkflowInstance | None: ...

    async def save_instance(self, db: AsyncSession, instance: WorkflowInstance) -> WorkflowInstance: ...

    async def save_transition(
        self, db: AsyncSession, transition: WorkflowTransition
    ) -> WorkflowTransition: ...

    async def attach_documents(
        self, db: AsyncSession, transition_id: UUID, document_ids: list[UUID]
    ) -> None: ...


class WorkflowAuditPort(Protocol):
    async def log_created(
        self,
        db: AsyncSession,
        *,
        user_id: UUID | None,
        instance_id: UUID,
        workflow_type: str,
        subject: SubjectReference,
        initial_state: str,
    ) -> None: ...

    async def log_transition(
        self,
        db: AsyncSession,
        *,
        user_id: UUID | None,
        instance_id: UUID,
        transition_id: UUID,
        from_state: str,
        to_state: str,
        observations: str | None,
        payload: TransitionPayload,
    ) -> None: ...


class WorkflowEventPublisherPort(Protocol):
    async def publish(self, db: AsyncSession, event: DomainEvent) -> None: ...


class TransitionGuardPort(Protocol):
    """Validação pré-transição (regras de negócio)."""

    async def before_transition(
        self,
        db: AsyncSession,
        instance: WorkflowInstance,
        payload: TransitionPayload,
    ) -> None: ...


class TransitionEffectPort(Protocol):
    """Efeitos colaterais pós-transição (sincronização com outros bounded contexts)."""

    async def after_transition(
        self,
        db: AsyncSession,
        instance: WorkflowInstance,
        payload: TransitionPayload,
        *,
        from_state: str,
    ) -> None: ...
