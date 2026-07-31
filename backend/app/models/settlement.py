"""Settlement obligations — traceable payables per sold lot."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Date, ForeignKey, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.tenant import FGLC_TENANT_ID

if TYPE_CHECKING:
    from app.models.real_estate import Client, Contract, Development, Lot
    from app.models.workflow import WorkflowInstance


class SettlementObligation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """One settlement obligation per sold lot — fully traceable to sale context."""

    __tablename__ = 'settlement_obligations'
    __table_args__ = (
        UniqueConstraint('lot_id', name='uq_settlement_obligations_lot'),
        UniqueConstraint('workflow_instance_id', name='uq_settlement_obligations_workflow'),
        Index('ix_settlement_obligations_development', 'development_id', 'deleted_at'),
        Index('ix_settlement_obligations_status', 'status', 'due_date', 'deleted_at'),
        Index('ix_settlement_obligations_tenant', 'tenant_id'),
        Index('ix_settlement_obligations_contract', 'contract_id'),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('tenants.id', ondelete='RESTRICT'),
        nullable=False,
        default=FGLC_TENANT_ID,
    )
    development_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('developments.id', ondelete='RESTRICT'),
        nullable=False,
    )
    lot_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('lots.id', ondelete='RESTRICT'),
        nullable=False,
    )
    client_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('clients.id', ondelete='SET NULL'),
        nullable=True,
    )
    contract_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('contracts.id', ondelete='SET NULL'),
        nullable=True,
    )
    workflow_instance_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('workflow_instances.id', ondelete='RESTRICT'),
        nullable=False,
    )
    commercial_agent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True,
    )
    source_obligation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('development_financial_obligations.id', ondelete='SET NULL'),
        nullable=True,
    )

    lot_code: Mapped[str] = mapped_column(String(120), nullable=False)
    contract_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    client_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    commercial_agent_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    development_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    workflow_reference: Mapped[str | None] = mapped_column(String(50), nullable=True)

    sale_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    amount_due: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default='pending')

    development: Mapped[Development] = relationship('Development', lazy='joined')
    lot: Mapped[Lot] = relationship('Lot', lazy='joined')
    client: Mapped[Client | None] = relationship('Client', lazy='joined')
    contract: Mapped[Contract | None] = relationship('Contract', lazy='joined')
    workflow: Mapped[WorkflowInstance] = relationship('WorkflowInstance', lazy='joined')
    payments: Mapped[list[SettlementPayment]] = relationship(
        'SettlementPayment',
        back_populates='settlement',
        lazy='selectin',
    )


class SettlementPayment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'settlement_payments'
    __table_args__ = (
        Index('ix_settlement_payments_settlement', 'settlement_id', 'deleted_at'),
        Index('ix_settlement_payments_date', 'payment_date'),
    )

    settlement_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('settlement_obligations.id', ondelete='RESTRICT'),
        nullable=False,
    )
    payment_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(40), nullable=False)
    bank: Mapped[str | None] = mapped_column(String(120), nullable=True)
    reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    registered_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True,
    )

    settlement: Mapped[SettlementObligation] = relationship(
        'SettlementObligation',
        back_populates='payments',
    )
    attachments: Mapped[list[SettlementPaymentAttachment]] = relationship(
        'SettlementPaymentAttachment',
        back_populates='payment',
        lazy='selectin',
    )


class SettlementPaymentAttachment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'settlement_payment_attachments'
    __table_args__ = (
        Index('ix_settlement_attachments_payment', 'payment_id', 'deleted_at'),
    )

    payment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('settlement_payments.id', ondelete='CASCADE'),
        nullable=False,
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    file_size: Mapped[int] = mapped_column(nullable=False, default=0)
    uploaded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True,
    )

    payment: Mapped[SettlementPayment] = relationship(
        'SettlementPayment',
        back_populates='attachments',
    )
