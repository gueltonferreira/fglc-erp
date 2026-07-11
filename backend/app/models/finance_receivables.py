"""Receivables, alocações e eventos do motor financeiro."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Index, Numeric, String, Text, Boolean
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Receivable(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Obrigação financeira em aberto vinculada a uma prestação."""

    __tablename__ = 'receivables'
    __table_args__ = (
        Index('ix_receivables_contract_status', 'contract_id', 'status', 'deleted_at'),
        Index('ix_receivables_payment', 'payment_id', 'deleted_at'),
    )

    reference_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    contract_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey('contracts.id', ondelete='CASCADE'), nullable=False
    )
    payment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey('payments.id', ondelete='CASCADE'), nullable=False
    )
    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey('clients.id', ondelete='RESTRICT'), nullable=False
    )
    lot_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey('lots.id', ondelete='RESTRICT'), nullable=False
    )
    principal_balance: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    interest_balance: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    penalty_balance: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    origin: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default='open', nullable=False)
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    payment: Mapped['Payment'] = relationship('Payment', back_populates='receivables')


class FinancialEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'financial_events'
    __table_args__ = (Index('ix_financial_events_contract', 'contract_id', 'created_at'),)

    contract_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey('contracts.id', ondelete='CASCADE'), nullable=False
    )
    payment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey('payments.id', ondelete='SET NULL'), nullable=True
    )
    receivable_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey('receivables.id', ondelete='SET NULL'), nullable=True
    )
    receipt_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey('receipts.id', ondelete='SET NULL'), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True
    )
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class PaymentAllocation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'payment_allocations'

    receipt_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey('receipts.id', ondelete='CASCADE'), nullable=False
    )
    payment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey('payments.id', ondelete='CASCADE'), nullable=False
    )
    allocation_type: Mapped[str] = mapped_column(String(30), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)


class PaymentPlanTemplate(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'payment_plan_templates'

    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    frequency: Mapped[str] = mapped_column(String(30), nullable=False)
    items_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    is_system: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True
    )


from app.models.real_estate import Payment  # noqa: E402
