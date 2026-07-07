"""create workflow engine tables

Revision ID: 007
Revises: 006
Create Date: 2026-07-02

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '007'
down_revision: Union[str, None] = '006'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'workflow_instances',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('reference_number', sa.String(length=50), nullable=False),
        sa.Column('workflow_type', sa.String(length=30), server_default='sale', nullable=False),
        sa.Column('current_state', sa.String(length=50), nullable=False),
        sa.Column('lead_id', sa.UUID(), nullable=False),
        sa.Column('client_id', sa.UUID(), nullable=True),
        sa.Column('lot_id', sa.UUID(), nullable=True),
        sa.Column('development_id', sa.UUID(), nullable=True),
        sa.Column('owner_id', sa.UUID(), nullable=True),
        sa.Column('started_by_id', sa.UUID(), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('cancelled_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('cancelled_reason', sa.Text(), nullable=True),
        sa.Column('metadata_json', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['client_id'], ['clients.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['development_id'], ['developments.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['lead_id'], ['leads.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['lot_id'], ['lots.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['started_by_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('reference_number'),
    )
    op.create_index('ix_workflow_instances_reference_number', 'workflow_instances', ['reference_number'], unique=False)
    op.create_index('ix_workflow_instances_state', 'workflow_instances', ['workflow_type', 'current_state', 'deleted_at'], unique=False)
    op.create_index('ix_workflow_instances_lead', 'workflow_instances', ['lead_id', 'deleted_at'], unique=False)
    op.create_index('ix_workflow_instances_lot', 'workflow_instances', ['lot_id', 'deleted_at'], unique=False)
    op.create_index('ix_workflow_instances_client', 'workflow_instances', ['client_id', 'deleted_at'], unique=False)
    op.create_index('ix_workflow_instances_deleted_at', 'workflow_instances', ['deleted_at'], unique=False)

    op.create_index(
        'uq_workflow_instances_active_lead',
        'workflow_instances',
        ['lead_id'],
        unique=True,
        postgresql_where=sa.text(
            "deleted_at IS NULL AND current_state NOT IN ('duat_issued', 'cancelled')"
        ),
    )

    op.create_table(
        'workflow_transitions',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('workflow_instance_id', sa.UUID(), nullable=False),
        sa.Column('from_state', sa.String(length=50), nullable=False),
        sa.Column('to_state', sa.String(length=50), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=True),
        sa.Column('transitioned_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('metadata_json', sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['workflow_instance_id'], ['workflow_instances.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_workflow_transitions_instance_date',
        'workflow_transitions',
        ['workflow_instance_id', 'transitioned_at'],
        unique=False,
    )
    op.create_index(
        'ix_workflow_transitions_user_date',
        'workflow_transitions',
        ['user_id', 'transitioned_at'],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index('ix_workflow_transitions_user_date', table_name='workflow_transitions')
    op.drop_index('ix_workflow_transitions_instance_date', table_name='workflow_transitions')
    op.drop_table('workflow_transitions')
    op.drop_index('uq_workflow_instances_active_lead', table_name='workflow_instances')
    op.drop_index('ix_workflow_instances_deleted_at', table_name='workflow_instances')
    op.drop_index('ix_workflow_instances_client', table_name='workflow_instances')
    op.drop_index('ix_workflow_instances_lot', table_name='workflow_instances')
    op.drop_index('ix_workflow_instances_lead', table_name='workflow_instances')
    op.drop_index('ix_workflow_instances_state', table_name='workflow_instances')
    op.drop_index('ix_workflow_instances_reference_number', table_name='workflow_instances')
    op.drop_table('workflow_instances')
