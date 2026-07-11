"""Extensões financeiras — multas, descontos e caixa.

Revision ID: 018
Revises: 017
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '018'
down_revision: Union[str, None] = '017'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'payments',
        sa.Column('penalty_amount', sa.Numeric(14, 2), nullable=False, server_default='0'),
    )
    op.add_column(
        'payments',
        sa.Column('discount_amount', sa.Numeric(14, 2), nullable=False, server_default='0'),
    )
    op.create_table(
        'cash_sessions',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('opened_by_id', sa.UUID(), nullable=False),
        sa.Column('closed_by_id', sa.UUID(), nullable=True),
        sa.Column('opened_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('status', sa.String(20), nullable=False, server_default='open'),
        sa.Column('opening_balance', sa.Numeric(14, 2), nullable=False, server_default='0'),
        sa.Column('closing_balance', sa.Numeric(14, 2), nullable=True),
        sa.Column('expected_cash', sa.Numeric(14, 2), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['opened_by_id'], ['users.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['closed_by_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_cash_sessions_status_opened',
        'cash_sessions',
        ['status', 'opened_at', 'deleted_at'],
    )


def downgrade() -> None:
    op.drop_index('ix_cash_sessions_status_opened', table_name='cash_sessions')
    op.drop_table('cash_sessions')
    op.drop_column('payments', 'discount_amount')
    op.drop_column('payments', 'penalty_amount')
