"""Create finance_tasks for Sales → Cashier entrada handoff."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '033'
down_revision = '032'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'finance_tasks',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            'tenant_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('tenants.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column('task_code', sa.String(40), nullable=False),
        sa.Column('task_type', sa.String(40), nullable=False, server_default='entrada'),
        sa.Column('status', sa.String(30), nullable=False, server_default='pending'),
        sa.Column(
            'responsible_department',
            sa.String(40),
            nullable=False,
            server_default='caixa',
        ),
        sa.Column(
            'workflow_instance_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('workflow_instances.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column(
            'contract_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('contracts.id', ondelete='SET NULL'),
            nullable=True,
        ),
        sa.Column(
            'client_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('clients.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column(
            'lot_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('lots.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column(
            'salesperson_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('users.id', ondelete='RESTRICT'),
            nullable=False,
        ),
        sa.Column('expected_amount', sa.Numeric(14, 2), nullable=False),
        sa.Column('payment_modality', sa.String(30), nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column(
            'payment_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('payments.id', ondelete='SET NULL'),
            nullable=True,
        ),
        sa.Column(
            'receipt_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('receipts.id', ondelete='SET NULL'),
            nullable=True,
        ),
        sa.Column(
            'completed_by_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('users.id', ondelete='SET NULL'),
            nullable=True,
        ),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('task_code', name='uq_finance_tasks_task_code'),
    )
    op.create_index('ix_finance_tasks_status_created', 'finance_tasks', ['status', 'created_at'])
    op.create_index('ix_finance_tasks_workflow', 'finance_tasks', ['workflow_instance_id'])
    op.create_index('ix_finance_tasks_tenant_id', 'finance_tasks', ['tenant_id'])
    op.create_index('ix_finance_tasks_task_code', 'finance_tasks', ['task_code'])


def downgrade() -> None:
    op.drop_index('ix_finance_tasks_task_code', table_name='finance_tasks')
    op.drop_index('ix_finance_tasks_tenant_id', table_name='finance_tasks')
    op.drop_index('ix_finance_tasks_workflow', table_name='finance_tasks')
    op.drop_index('ix_finance_tasks_status_created', table_name='finance_tasks')
    op.drop_table('finance_tasks')
