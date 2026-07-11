"""Serviços pós-venda e documentação comercial — independentes do workflow de venda."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.user import User


class SaleDocumentationItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Documento formal associado a um negócio (contrato, quitação, DUAT registado, etc.)."""

    __tablename__ = 'sale_documentation_items'
    __table_args__ = (
        Index('ix_sale_docs_workflow_type', 'workflow_instance_id', 'document_type', 'deleted_at'),
        Index('ix_sale_docs_status', 'status', 'deleted_at'),
    )

    workflow_instance_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('workflow_instances.id', ondelete='CASCADE'),
        nullable=False,
    )
    contract_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('contracts.id', ondelete='SET NULL'),
        nullable=True,
    )
    document_type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default='draft', nullable=False)
    reference_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    version: Mapped[int] = mapped_column(default=1, nullable=False)
    issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    issued_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True
    )
    responsible_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    issued_by: Mapped[User | None] = relationship('User', foreign_keys=[issued_by_id])
    responsible: Mapped[User | None] = relationship('User', foreign_keys=[responsible_id])
    attachments: Mapped[list['SaleDocumentationAttachment']] = relationship(
        'SaleDocumentationAttachment', back_populates='documentation_item'
    )
    events: Mapped[list['SaleDocumentationEvent']] = relationship(
        'SaleDocumentationEvent', back_populates='documentation_item'
    )


class SaleDocumentationAttachment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'sale_documentation_attachments'

    documentation_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('sale_documentation_items.id', ondelete='CASCADE'),
        nullable=False,
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    file_size: Mapped[int | None] = mapped_column(nullable=True)
    version: Mapped[int] = mapped_column(default=1, nullable=False)
    uploaded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True
    )

    documentation_item: Mapped[SaleDocumentationItem] = relationship(
        'SaleDocumentationItem', back_populates='attachments'
    )
    uploaded_by: Mapped[User | None] = relationship('User')


class SaleDocumentationEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'sale_documentation_events'

    documentation_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('sale_documentation_items.id', ondelete='CASCADE'),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    documentation_item: Mapped[SaleDocumentationItem] = relationship(
        'SaleDocumentationItem', back_populates='events'
    )
    user: Mapped[User | None] = relationship('User')


class PostSaleService(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Serviço administrativo pós-venda (DUAT, desanexação, certidões, etc.)."""

    __tablename__ = 'post_sale_services'
    __table_args__ = (
        UniqueConstraint('reference_number', name='uq_post_sale_services_reference'),
        Index('ix_post_sale_services_status', 'status', 'deleted_at'),
        Index('ix_post_sale_services_type', 'service_type', 'deleted_at'),
        Index('ix_post_sale_services_client', 'client_id', 'deleted_at'),
    )

    reference_number: Mapped[str] = mapped_column(String(50), nullable=False)
    service_type: Mapped[str] = mapped_column(String(50), nullable=False)
    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey('clients.id', ondelete='RESTRICT'), nullable=False
    )
    lot_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey('lots.id', ondelete='RESTRICT'), nullable=False
    )
    workflow_instance_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('workflow_instances.id', ondelete='SET NULL'),
        nullable=True,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    responsible_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True
    )
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default='requested', nullable=False)
    handled_by_fglc: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True
    )

    client: Mapped['Client'] = relationship('Client')
    lot: Mapped['Lot'] = relationship('Lot')
    responsible: Mapped[User | None] = relationship('User', foreign_keys=[responsible_id])
    created_by: Mapped[User | None] = relationship('User', foreign_keys=[created_by_id])
    charges: Mapped[list['PostSaleCharge']] = relationship('PostSaleCharge', back_populates='service')


class PostSaleCharge(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'post_sale_charges'
    __table_args__ = (
        Index('ix_post_sale_charges_service', 'service_id', 'deleted_at'),
        Index('ix_post_sale_charges_status', 'status', 'deleted_at'),
    )

    service_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('post_sale_services.id', ondelete='CASCADE'),
        nullable=False,
    )
    charge_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    amount_due: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default='pending', nullable=False)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    payment_method: Mapped[str | None] = mapped_column(String(50), nullable=True)
    bank_reference: Mapped[str | None] = mapped_column(String(120), nullable=True)

    service: Mapped[PostSaleService] = relationship('PostSaleService', back_populates='charges')
    receipts: Mapped[list['PostSaleReceipt']] = relationship('PostSaleReceipt', back_populates='charge')


class PostSaleReceipt(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = 'post_sale_receipts'
    __table_args__ = (Index('ix_post_sale_receipts_charge', 'charge_id', 'deleted_at'),)

    charge_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('post_sale_charges.id', ondelete='RESTRICT'),
        nullable=False,
    )
    receipt_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    issued_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), nullable=True
    )
    status: Mapped[str] = mapped_column(String(30), default='issued', nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    charge: Mapped[PostSaleCharge] = relationship('PostSaleCharge', back_populates='receipts')
    issued_by: Mapped[User | None] = relationship('User')


# Avoid circular imports in type hints
from app.models.real_estate import Client, Lot  # noqa: E402
