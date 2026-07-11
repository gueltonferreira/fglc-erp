"""Motor financeiro: receivables, eventos, planos flexíveis, juros.

Revision ID: 020
Revises: 019
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '020'
down_revision: Union[str, None] = '019'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('developments', sa.Column('finance_config', postgresql.JSONB(), nullable=True))

    op.add_column('payments', sa.Column('original_amount', sa.Numeric(14, 2), nullable=True))
    op.add_column('payments', sa.Column('current_balance', sa.Numeric(14, 2), nullable=True))
    op.add_column('payments', sa.Column('accrued_interest', sa.Numeric(14, 2), server_default='0', nullable=False))
    op.add_column('payments', sa.Column('liquidated_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('payments', sa.Column('sort_order', sa.Integer(), server_default='0', nullable=False))
    op.add_column('payments', sa.Column('plan_version', sa.Integer(), server_default='1', nullable=False))

    op.execute(
        """
        UPDATE payments
        SET original_amount = amount_due,
            current_balance = GREATEST(amount_due + COALESCE(penalty_amount, 0) - COALESCE(discount_amount, 0) - COALESCE(amount_paid, 0), 0)
        WHERE deleted_at IS NULL
        """
    )
    op.alter_column('payments', 'original_amount', nullable=False)
    op.alter_column('payments', 'current_balance', nullable=False)

    op.execute(
        """
        UPDATE payments SET liquidated_at = paid_at
        WHERE status = 'paid' AND paid_at IS NOT NULL AND deleted_at IS NULL
        """
    )

    op.create_table(
        'receivables',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('reference_number', sa.String(50), nullable=False, unique=True),
        sa.Column('contract_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('contracts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('payment_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('payments.id', ondelete='CASCADE'), nullable=False),
        sa.Column('client_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('clients.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('lot_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('lots.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('principal_balance', sa.Numeric(14, 2), nullable=False),
        sa.Column('interest_balance', sa.Numeric(14, 2), server_default='0', nullable=False),
        sa.Column('penalty_balance', sa.Numeric(14, 2), server_default='0', nullable=False),
        sa.Column('discount_amount', sa.Numeric(14, 2), server_default='0', nullable=False),
        sa.Column('due_date', sa.Date(), nullable=False),
        sa.Column('origin', sa.String(50), nullable=False),
        sa.Column('status', sa.String(30), server_default='open', nullable=False),
        sa.Column('settled_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_receivables_contract_status', 'receivables', ['contract_id', 'status', 'deleted_at'])
    op.create_index('ix_receivables_payment', 'receivables', ['payment_id', 'deleted_at'])

    op.create_table(
        'financial_events',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('contract_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('contracts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('payment_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('payments.id', ondelete='SET NULL'), nullable=True),
        sa.Column('receivable_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('receivables.id', ondelete='SET NULL'), nullable=True),
        sa.Column('receipt_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('receipts.id', ondelete='SET NULL'), nullable=True),
        sa.Column('event_type', sa.String(50), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('amount', sa.Numeric(14, 2), nullable=True),
        sa.Column('metadata_json', postgresql.JSONB(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_financial_events_contract', 'financial_events', ['contract_id', 'created_at'])

    op.create_table(
        'payment_allocations',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('receipt_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('receipts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('payment_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('payments.id', ondelete='CASCADE'), nullable=False),
        sa.Column('allocation_type', sa.String(30), nullable=False),
        sa.Column('amount', sa.Numeric(14, 2), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        'payment_plan_templates',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('code', sa.String(50), nullable=False, unique=True),
        sa.Column('name', sa.String(150), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('frequency', sa.String(30), nullable=False),
        sa.Column('items_json', postgresql.JSONB(), nullable=False),
        sa.Column('is_system', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('created_by_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )

    # Backfill receivables for existing partial/overdue payments
    op.execute(
        """
        INSERT INTO receivables (
            id, reference_number, contract_id, payment_id, client_id, lot_id,
            principal_balance, interest_balance, penalty_balance, discount_amount,
            due_date, origin, status, created_at, updated_at
        )
        SELECT
            gen_random_uuid(),
            'RCV-MIG-' || substr(p.id::text, 1, 8),
            p.contract_id,
            p.id,
            c.client_id,
            c.lot_id,
            GREATEST(p.amount_due - COALESCE(p.amount_paid, 0), 0),
            COALESCE(p.accrued_interest, 0),
            COALESCE(p.penalty_amount, 0),
            COALESCE(p.discount_amount, 0),
            p.due_date,
            'migration',
            CASE WHEN p.status = 'partial' THEN 'partial' ELSE 'open' END,
            now(),
            now()
        FROM payments p
        JOIN contracts c ON c.id = p.contract_id
        WHERE p.deleted_at IS NULL
          AND p.status IN ('partial', 'overdue')
          AND GREATEST(p.amount_due + COALESCE(p.penalty_amount, 0) - COALESCE(p.discount_amount, 0) - COALESCE(p.amount_paid, 0), 0) > 0
        """
    )


def downgrade() -> None:
    op.drop_table('payment_plan_templates')
    op.drop_table('payment_allocations')
    op.drop_table('financial_events')
    op.drop_table('receivables')
    op.drop_column('payments', 'plan_version')
    op.drop_column('payments', 'sort_order')
    op.drop_column('payments', 'liquidated_at')
    op.drop_column('payments', 'accrued_interest')
    op.drop_column('payments', 'current_balance')
    op.drop_column('payments', 'original_amount')
    op.drop_column('developments', 'finance_config')
