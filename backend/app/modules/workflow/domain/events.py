from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4

from app.modules.workflow.domain.value_objects import GeoLocation, SubjectReference


@dataclass(frozen=True, slots=True)
class DomainEvent:
    event_id: UUID = field(default_factory=uuid4)
    occurred_at: datetime = field(default_factory=lambda: datetime.now().astimezone())
    aggregate_id: UUID | None = None
    aggregate_type: str = 'workflow_instance'

    @property
    def event_type(self) -> str:
        raise NotImplementedError


@dataclass(frozen=True, slots=True)
class WorkflowInstanceStarted(DomainEvent):
    workflow_type: str = ''
    subject: SubjectReference | None = None
    initial_state: str = ''
    started_by_id: UUID | None = None
    reference_number: str = ''

    @property
    def event_type(self) -> str:
        return 'workflow.instance.started'


@dataclass(frozen=True, slots=True)
class WorkflowStateChanged(DomainEvent):
    workflow_type: str = ''
    from_state: str = ''
    to_state: str = ''
    transition_id: UUID | None = None
    user_id: UUID | None = None
    observations: str | None = None
    document_ids: tuple[UUID, ...] = ()
    location: GeoLocation | None = None

    @property
    def event_type(self) -> str:
        return 'workflow.state.changed'


@dataclass(frozen=True, slots=True)
class WorkflowInstanceCompleted(DomainEvent):
    workflow_type: str = ''
    final_state: str = ''

    @property
    def event_type(self) -> str:
        return 'workflow.instance.completed'


@dataclass(frozen=True, slots=True)
class WorkflowInstanceCancelled(DomainEvent):
    workflow_type: str = ''
    from_state: str = ''
    reason: str | None = None
    user_id: UUID | None = None

    @property
    def event_type(self) -> str:
        return 'workflow.instance.cancelled'
