"""Finance tasks — Sales → Cashier handoff for entrada/quitação at Reserva."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.tenant import FGLC_TENANT_ID


class FinanceTask(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Pending cashier work item created by Sales at Register Entry."""

    __tablename__ = 'finance_tasks'
    __table_args__ = (
        UniqueConstraint('task_code', name='uq_finance_tasks_task_code'),
        Index('ix_finance_tasks_status_created', 'status', 'created_at'),
        Index('ix_finance_tasks_workflow', 'workflow_instance_id'),
        Index('ix_finance_tasks_tenant_id', 'tenant_id'),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('tenants.id', ondelete='RESTRICT'),
        nullable=False,
        default=FGLC_TENANT_ID,
    )
    task_code: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    # entrada | quitacao — Register Entry family
    task_type: Mapped[str] = mapped_column(String(40), nullable=False, default='entrada')
    status: Mapped[str] = mapped_column(String(30), nullable=False, default='pending', index=True)
    responsible_department: Mapped[str] = mapped_column(String(40), nullable=False, default='caixa')

    workflow_instance_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('workflow_instances.id', ondelete='RESTRICT'),
        nullable=False,
    )
    contract_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('contracts.id', ondelete='SET NULL'),
        nullable=True,
    )
    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('clients.id', ondelete='RESTRICT'),
        nullable=False,
    )
    lot_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('lots.id', ondelete='RESTRICT'),
        nullable=False,
    )
    salesperson_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='RESTRICT'),
        nullable=False,
    )

    expected_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    payment_modality: Mapped[str] = mapped_column(String(30), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    payment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('payments.id', ondelete='SET NULL'),
        nullable=True,
    )
    receipt_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('receipts.id', ondelete='SET NULL'),
        nullable=True,
    )
    completed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True,
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
