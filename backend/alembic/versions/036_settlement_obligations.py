"""Settlement obligations — traceable per-lot payables replacing aggregate obligations."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '036'
down_revision = '035'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'settlement_obligations',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            'tenant_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('tenants.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column(
            'development_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('developments.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column(
            'lot_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('lots.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column(
            'client_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('clients.id', ondelete='SET NULL'),
            nullable=True,
        ),
        sa.Column(
            'contract_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('contracts.id', ondelete='SET NULL'),
            nullable=True,
        ),
        sa.Column(
            'workflow_instance_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('workflow_instances.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column(
            'commercial_agent_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('users.id', ondelete='SET NULL'),
            nullable=True,
        ),
        sa.Column(
            'source_obligation_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('development_financial_obligations.id', ondelete='SET NULL'),
            nullable=True,
        ),
        sa.Column('lot_code', sa.String(120), nullable=False),
        sa.Column('contract_number', sa.String(50), nullable=True),
        sa.Column('client_name', sa.String(200), nullable=True),
        sa.Column('commercial_agent_name', sa.String(200), nullable=True),
        sa.Column('development_name', sa.String(200), nullable=True),
        sa.Column('workflow_reference', sa.String(50), nullable=True),
        sa.Column('sale_value', sa.Numeric(14, 2), nullable=False, server_default='0'),
        sa.Column('amount_due', sa.Numeric(14, 2), nullable=False, server_default='0'),
        sa.Column('due_date', sa.Date(), nullable=True),
        sa.Column('status', sa.String(20), nullable=False, server_default='pending'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('lot_id', name='uq_settlement_obligations_lot'),
        sa.UniqueConstraint('workflow_instance_id', name='uq_settlement_obligations_workflow'),
    )
    op.create_index(
        'ix_settlement_obligations_development',
        'settlement_obligations',
        ['development_id', 'deleted_at'],
    )
    op.create_index(
        'ix_settlement_obligations_status',
        'settlement_obligations',
        ['status', 'due_date', 'deleted_at'],
    )
    op.create_index('ix_settlement_obligations_tenant', 'settlement_obligations', ['tenant_id'])
    op.create_index('ix_settlement_obligations_contract', 'settlement_obligations', ['contract_id'])

    op.create_table(
        'settlement_payments',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            'settlement_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('settlement_obligations.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column('payment_date', sa.Date(), nullable=False),
        sa.Column('amount', sa.Numeric(14, 2), nullable=False),
        sa.Column('payment_method', sa.String(40), nullable=False),
        sa.Column('bank', sa.String(120), nullable=True),
        sa.Column('reference', sa.String(120), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column(
            'registered_by_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('users.id', ondelete='SET NULL'),
            nullable=True,
        ),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        'ix_settlement_payments_settlement',
        'settlement_payments',
        ['settlement_id', 'deleted_at'],
    )
    op.create_index('ix_settlement_payments_date', 'settlement_payments', ['payment_date'])

    op.create_table(
        'settlement_payment_attachments',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            'payment_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('settlement_payments.id', ondelete='CASCADE'),
            nullable=False,
        ),
        sa.Column('file_name', sa.String(255), nullable=False),
        sa.Column('file_path', sa.String(500), nullable=False),
        sa.Column('mime_type', sa.String(120), nullable=True),
        sa.Column('file_size', sa.Integer(), nullable=False, server_default='0'),
        sa.Column(
            'uploaded_by_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('users.id', ondelete='SET NULL'),
            nullable=True,
        ),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        'ix_settlement_attachments_payment',
        'settlement_payment_attachments',
        ['payment_id', 'deleted_at'],
    )


def downgrade() -> None:
    op.drop_table('settlement_payment_attachments')
    op.drop_table('settlement_payments')
    op.drop_table('settlement_obligations')
