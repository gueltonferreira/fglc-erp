import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.real_estate import Document
from app.models.user import User


class WorkflowInstance(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Instância de um processo de negócio gerido pelo Workflow Engine."""

    __tablename__ = 'workflow_instances'
    __table_args__ = (
        Index('ix_workflow_instances_state', 'workflow_type', 'current_state', 'deleted_at'),
        Index('ix_workflow_instances_subject', 'subject_type', 'subject_id', 'deleted_at'),
        Index('ix_workflow_instances_lead', 'lead_id', 'deleted_at'),
        Index('ix_workflow_instances_lot', 'lot_id', 'deleted_at'),
        Index('ix_workflow_instances_client', 'client_id', 'deleted_at'),
    )

    reference_number: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    workflow_type: Mapped[str] = mapped_column(String(50), nullable=False)
    current_state: Mapped[str] = mapped_column(String(50), nullable=False)
    version: Mapped[int] = mapped_column(default=1, nullable=False)

    subject_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    subject_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)

    # Contexto denormalizado (venda de lote) — opcional para outros processos
    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('leads.id', ondelete='RESTRICT'),
        nullable=True,
        index=True,
    )
    client_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('clients.id', ondelete='SET NULL'),
        nullable=True,
    )
    lot_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('lots.id', ondelete='SET NULL'),
        nullable=True,
    )
    development_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('developments.id', ondelete='SET NULL'),
        nullable=True,
    )

    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True,
    )
    started_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    context_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    contract_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('contracts.id', ondelete='SET NULL'),
        nullable=True,
        index=True,
    )

    owner: Mapped[User | None] = relationship('User', foreign_keys=[owner_id])
    started_by: Mapped[User | None] = relationship('User', foreign_keys=[started_by_id])
    transitions: Mapped[list['WorkflowTransition']] = relationship(
        'WorkflowTransition',
        back_populates='workflow_instance',
        cascade='all, delete-orphan',
        order_by='WorkflowTransition.transitioned_at',
    )


class WorkflowTransition(Base, UUIDPrimaryKeyMixin):
    """Registo imutável de transição — log de auditoria do processo."""

    __tablename__ = 'workflow_transitions'
    __table_args__ = (
        Index('ix_workflow_transitions_instance_date', 'workflow_instance_id', 'transitioned_at'),
        Index('ix_workflow_transitions_user_date', 'user_id', 'transitioned_at'),
    )

    workflow_instance_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('workflow_instances.id', ondelete='CASCADE'),
        nullable=False,
    )
    from_state: Mapped[str] = mapped_column(String(50), nullable=False)
    to_state: Mapped[str] = mapped_column(String(50), nullable=False)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True,
    )
    transitioned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    observations: Mapped[str | None] = mapped_column(Text, nullable=True)
    location_label: Mapped[str | None] = mapped_column(String(255), nullable=True)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 7), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 7), nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    workflow_instance: Mapped[WorkflowInstance] = relationship(
        'WorkflowInstance', back_populates='transitions'
    )
    user: Mapped[User | None] = relationship('User')
    documents: Mapped[list['WorkflowTransitionDocument']] = relationship(
        'WorkflowTransitionDocument',
        back_populates='transition',
        cascade='all, delete-orphan',
    )


class WorkflowTransitionDocument(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Documentos anexados a uma transição específica."""

    __tablename__ = 'workflow_transition_documents'
    __table_args__ = (
        Index(
            'ix_workflow_transition_documents_transition',
            'workflow_transition_id',
        ),
    )

    workflow_transition_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('workflow_transitions.id', ondelete='CASCADE'),
        nullable=False,
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('documents.id', ondelete='RESTRICT'),
        nullable=False,
    )

    transition: Mapped[WorkflowTransition] = relationship(
        'WorkflowTransition', back_populates='documents'
    )
    document: Mapped[Document] = relationship('Document')


class WorkflowEventLog(Base, UUIDPrimaryKeyMixin):
    """
    Outbox de eventos de domínio — base para notificações assíncronas futuras.
  """

    __tablename__ = 'workflow_event_log'
    __table_args__ = (
        Index('ix_workflow_event_log_type_date', 'event_type', 'occurred_at'),
        Index('ix_workflow_event_log_aggregate', 'aggregate_type', 'aggregate_id', 'occurred_at'),
        Index('ix_workflow_event_log_unpublished', 'published_at', 'occurred_at'),
    )

    event_type: Mapped[str] = mapped_column(String(120), nullable=False)
    aggregate_type: Mapped[str] = mapped_column(String(80), default='workflow_instance', nullable=False)
    aggregate_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
