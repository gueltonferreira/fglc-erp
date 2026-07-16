"""Approval Engine ORM models — configuration-driven, multi-module."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.user import User


class ApprovalOperation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Catalog of operations that may require approval (payment.reverse, …)."""

    __tablename__ = 'approval_operations'
    __table_args__ = (
        UniqueConstraint('code', name='uq_approval_operations_code'),
        Index('ix_approval_operations_module', 'module', 'deleted_at'),
    )

    code: Mapped[str] = mapped_column(String(80), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    module: Mapped[str] = mapped_column(String(60), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ApprovalEscalationPath(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'approval_escalation_paths'
    __table_args__ = (UniqueConstraint('code', name='uq_approval_escalation_paths_code'),)

    code: Mapped[str] = mapped_column(String(80), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    levels: Mapped[list[ApprovalEscalationLevel]] = relationship(
        'ApprovalEscalationLevel',
        back_populates='path',
        order_by='ApprovalEscalationLevel.level_order',
    )


class ApprovalEscalationLevel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'approval_escalation_levels'
    __table_args__ = (
        UniqueConstraint('path_id', 'level_order', name='uq_approval_escalation_level_order'),
        Index('ix_approval_escalation_levels_path', 'path_id', 'deleted_at'),
    )

    path_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey('approval_escalation_paths.id', ondelete='CASCADE'), nullable=False
    )
    level_order: Mapped[int] = mapped_column(Integer, nullable=False)
    resolver_type: Mapped[str] = mapped_column(String(30), nullable=False)  # role | user | department
    resolver_value: Mapped[str] = mapped_column(String(120), nullable=False)
    sla_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)

    path: Mapped[ApprovalEscalationPath] = relationship('ApprovalEscalationPath', back_populates='levels')


class ApprovalPolicy(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'approval_policies'
    __table_args__ = (
        UniqueConstraint('code', name='uq_approval_policies_code'),
        Index('ix_approval_policies_operation', 'operation_code', 'is_active', 'deleted_at'),
    )

    code: Mapped[str] = mapped_column(String(80), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    operation_code: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    # sequential | parallel
    mode: Mapped[str] = mapped_column(String(20), default='sequential', nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    # JSON conditions e.g. {"min_amount": 10000, "min_discount_pct": 5}
    conditions: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    required_approvals: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    sla_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    escalation_path_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey('approval_escalation_paths.id', ondelete='SET NULL'), nullable=True
    )
    auto_execute: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    steps: Mapped[list[ApprovalPolicyStep]] = relationship(
        'ApprovalPolicyStep',
        back_populates='policy',
        order_by='ApprovalPolicyStep.step_order',
    )
    escalation_path: Mapped[ApprovalEscalationPath | None] = relationship('ApprovalEscalationPath')


class ApprovalPolicyStep(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'approval_policy_steps'
    __table_args__ = (
        UniqueConstraint('policy_id', 'step_order', name='uq_approval_policy_step_order'),
        Index('ix_approval_policy_steps_policy', 'policy_id', 'deleted_at'),
    )

    policy_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey('approval_policies.id', ondelete='CASCADE'), nullable=False
    )
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    # role | user | department | permission
    resolver_type: Mapped[str] = mapped_column(String(30), nullable=False)
    resolver_value: Mapped[str] = mapped_column(String(120), nullable=False)
    # Steps with same parallel_group run in parallel within sequential outer order
    parallel_group: Mapped[int | None] = mapped_column(Integer, nullable=True)
    required_approvals: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    sla_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)

    policy: Mapped[ApprovalPolicy] = relationship('ApprovalPolicy', back_populates='steps')


class ApprovalDelegation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'approval_delegations'
    __table_args__ = (
        Index('ix_approval_delegations_from', 'from_user_id', 'starts_at', 'ends_at', 'deleted_at'),
        Index('ix_approval_delegations_to', 'to_user_id', 'deleted_at'),
    )

    from_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey('users.id', ondelete='CASCADE'), nullable=False
    )
    to_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey('users.id', ondelete='CASCADE'), nullable=False
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    from_user: Mapped[User] = relationship('User', foreign_keys=[from_user_id])
    to_user: Mapped[User] = relationship('User', foreign_keys=[to_user_id])


class ApprovalRequest(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'approval_requests'
    __table_args__ = (
        UniqueConstraint('reference_number', name='uq_approval_requests_reference'),
        Index('ix_approval_requests_status', 'status', 'deleted_at'),
        Index('ix_approval_requests_operation', 'operation_code', 'deleted_at'),
        Index('ix_approval_requests_entity_action', 'entity', 'action', 'deleted_at'),
        Index('ix_approval_requests_requester', 'requested_by_id', 'deleted_at'),
        Index('ix_approval_requests_subject', 'subject_type', 'subject_id'),
        Index(
            'uq_approval_requests_idempotency_key',
            'idempotency_key',
            unique=True,
            postgresql_where=text('deleted_at IS NULL AND idempotency_key IS NOT NULL'),
        ),
    )

    reference_number: Mapped[str] = mapped_column(String(50), nullable=False)
    entity: Mapped[str] = mapped_column(String(80), nullable=False)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    operation_code: Mapped[str] = mapped_column(String(80), nullable=False)
    request_metadata: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    lock_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    approval_token: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    token_assignee_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True
    )
    policy_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey('approval_policies.id', ondelete='SET NULL'), nullable=True
    )
    subject_type: Mapped[str] = mapped_column(String(80), nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default='pending', nullable=False)
    mode: Mapped[str] = mapped_column(String(20), default='sequential', nullable=False)
    requested_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey('users.id', ondelete='RESTRICT'), nullable=False
    )
    payload: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    context_snapshot: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    current_step_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    escalation_level: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sla_deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)

    requested_by: Mapped[User] = relationship('User', foreign_keys=[requested_by_id])
    token_assignee: Mapped[User | None] = relationship('User', foreign_keys=[token_assignee_id])
    policy: Mapped[ApprovalPolicy | None] = relationship('ApprovalPolicy')
    steps: Mapped[list[ApprovalRequestStep]] = relationship(
        'ApprovalRequestStep',
        back_populates='request',
        order_by='ApprovalRequestStep.step_order',
    )
    decisions: Mapped[list[ApprovalDecision]] = relationship(
        'ApprovalDecision', back_populates='request', order_by='ApprovalDecision.created_at'
    )
    execution: Mapped[ApprovalExecution | None] = relationship(
        'ApprovalExecution', back_populates='request', uselist=False
    )


class ApprovalRequestStep(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'approval_request_steps'
    __table_args__ = (
        Index('ix_approval_request_steps_request', 'request_id', 'status', 'deleted_at'),
        Index('ix_approval_request_steps_assignee', 'assignee_user_id', 'status', 'deleted_at'),
    )

    request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey('approval_requests.id', ondelete='CASCADE'), nullable=False
    )
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default='pending', nullable=False)
    resolver_type: Mapped[str] = mapped_column(String(30), nullable=False)
    resolver_value: Mapped[str] = mapped_column(String(120), nullable=False)
    parallel_group: Mapped[int | None] = mapped_column(Integer, nullable=True)
    required_approvals: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    approval_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    assignee_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True
    )
    delegated_from_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True
    )
    sla_deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reassignment_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    request: Mapped[ApprovalRequest] = relationship('ApprovalRequest', back_populates='steps')
    assignee: Mapped[User | None] = relationship('User', foreign_keys=[assignee_user_id])


class ApprovalDecision(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'approval_decisions'
    __table_args__ = (Index('ix_approval_decisions_request', 'request_id', 'created_at'),)

    request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey('approval_requests.id', ondelete='CASCADE'), nullable=False
    )
    step_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey('approval_request_steps.id', ondelete='SET NULL'), nullable=True
    )
    actor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey('users.id', ondelete='RESTRICT'), nullable=False
    )
    # approve | reject | escalate | cancel | delegate
    action: Mapped[str] = mapped_column(String(30), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    request: Mapped[ApprovalRequest] = relationship('ApprovalRequest', back_populates='decisions')
    actor: Mapped[User] = relationship('User')


class ApprovalExecution(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'approval_executions'
    __table_args__ = (UniqueConstraint('request_id', name='uq_approval_executions_request'),)

    request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey('approval_requests.id', ondelete='CASCADE'), nullable=False
    )
    executed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True
    )
    status: Mapped[str] = mapped_column(String(30), default='success', nullable=False)
    result_payload: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    request: Mapped[ApprovalRequest] = relationship('ApprovalRequest', back_populates='execution')
