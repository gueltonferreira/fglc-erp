"""Development financial obligations — payables tied to sold lots per development."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Date, DateTime, ForeignKey, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.tenant import FGLC_TENANT_ID

if TYPE_CHECKING:
    from app.models.real_estate import Development


class DevelopmentFinancialObligation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'development_financial_obligations'
    __table_args__ = (
        Index('ix_dev_obligations_development', 'development_id'),
        Index('ix_dev_obligations_status', 'status', 'deleted_at'),
        Index('ix_dev_obligations_tenant', 'tenant_id'),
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
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default='active')
    calculation_rule_type: Mapped[str] = mapped_column(String(60), nullable=False)
    rule_config: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True,
    )
    updated_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True,
    )

    development: Mapped[Development] = relationship('Development', lazy='joined')
    payments: Mapped[list[DevelopmentObligationPayment]] = relationship(
        'DevelopmentObligationPayment',
        back_populates='obligation',
        lazy='selectin',
    )


class DevelopmentObligationPayment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'development_obligation_payments'
    __table_args__ = (
        Index('ix_dev_obligation_payments_obligation', 'obligation_id', 'deleted_at'),
        Index('ix_dev_obligation_payments_date', 'payment_date'),
    )

    obligation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('development_financial_obligations.id', ondelete='RESTRICT'),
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

    obligation: Mapped[DevelopmentFinancialObligation] = relationship(
        'DevelopmentFinancialObligation',
        back_populates='payments',
    )
    attachments: Mapped[list[DevelopmentObligationPaymentAttachment]] = relationship(
        'DevelopmentObligationPaymentAttachment',
        back_populates='payment',
        lazy='selectin',
    )


class DevelopmentObligationPaymentAttachment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'development_obligation_payment_attachments'
    __table_args__ = (
        Index('ix_dev_obligation_attachments_payment', 'payment_id', 'deleted_at'),
    )

    payment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('development_obligation_payments.id', ondelete='CASCADE'),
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

    payment: Mapped[DevelopmentObligationPayment] = relationship(
        'DevelopmentObligationPayment',
        back_populates='attachments',
    )


class DevelopmentObligationLotEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Audit trail when a sold lot affects obligation balance."""

    __tablename__ = 'development_obligation_lot_events'
    __table_args__ = (
        UniqueConstraint('obligation_id', 'lot_id', name='uq_dev_obligation_lot_event'),
        Index('ix_dev_obligation_lot_events_obligation', 'obligation_id'),
    )

    obligation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('development_financial_obligations.id', ondelete='CASCADE'),
        nullable=False,
    )
    lot_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('lots.id', ondelete='CASCADE'),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(String(30), nullable=False, default='lot_sold')
    amount_added: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
