"""evolve workflow engine to generic architecture

Revision ID: 008
Revises: 007
Create Date: 2026-07-02

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '008'
down_revision: Union[str, None] = '007'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Instâncias — modelo genérico
    op.add_column('workflow_instances', sa.Column('subject_type', sa.String(length=80), nullable=True))
    op.add_column('workflow_instances', sa.Column('subject_id', sa.UUID(), nullable=True))
    op.add_column('workflow_instances', sa.Column('version', sa.Integer(), server_default='1', nullable=False))
    op.add_column('workflow_instances', sa.Column('context_json', postgresql.JSONB(), nullable=True))

    op.execute(
        """
        UPDATE workflow_instances
        SET subject_type = 'lead',
            subject_id = lead_id,
            context_json = jsonb_build_object(
                'lead_id', lead_id::text,
                'client_id', client_id::text,
                'lot_id', lot_id::text,
                'development_id', development_id::text
            )
        WHERE subject_type IS NULL
        """
    )

    op.alter_column('workflow_instances', 'subject_type', nullable=False)
    op.alter_column('workflow_instances', 'subject_id', nullable=False)
    op.alter_column('workflow_instances', 'lead_id', nullable=True)

    op.execute("UPDATE workflow_instances SET workflow_type = 'sale_lot' WHERE workflow_type = 'sale'")
    op.execute(
        """
        UPDATE workflow_instances
        SET current_state = 'entrada_recebida'
        WHERE current_state = 'down_payment_paid'
        """
    )

    op.drop_index('uq_workflow_instances_active_lead', table_name='workflow_instances')
    op.create_index(
        'uq_workflow_instances_active_subject',
        'workflow_instances',
        ['workflow_type', 'subject_type', 'subject_id'],
        unique=True,
        postgresql_where=sa.text(
            "deleted_at IS NULL AND current_state NOT IN ('completed', 'cancelled')"
        ),
    )
    op.create_index(
        'ix_workflow_instances_subject',
        'workflow_instances',
        ['subject_type', 'subject_id', 'deleted_at'],
        unique=False,
    )

    # Transições — observações, localização, documentos
    op.add_column('workflow_transitions', sa.Column('observations', sa.Text(), nullable=True))
    op.add_column('workflow_transitions', sa.Column('location_label', sa.String(length=255), nullable=True))
    op.add_column('workflow_transitions', sa.Column('latitude', sa.Numeric(precision=10, scale=7), nullable=True))
    op.add_column('workflow_transitions', sa.Column('longitude', sa.Numeric(precision=10, scale=7), nullable=True))

    op.execute(
        """
        UPDATE workflow_transitions
        SET observations = reason
        WHERE observations IS NULL AND reason IS NOT NULL
        """
    )
    op.execute(
        """
        UPDATE workflow_transitions
        SET to_state = 'entrada_recebida'
        WHERE to_state = 'down_payment_paid'
        """
    )
    op.execute(
        """
        UPDATE workflow_transitions
        SET from_state = 'entrada_recebida'
        WHERE from_state = 'down_payment_paid'
        """
    )

    op.drop_column('workflow_transitions', 'reason')

    op.create_table(
        'workflow_transition_documents',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('workflow_transition_id', sa.UUID(), nullable=False),
        sa.Column('document_id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['document_id'], ['documents.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['workflow_transition_id'], ['workflow_transitions.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_workflow_transition_documents_transition',
        'workflow_transition_documents',
        ['workflow_transition_id'],
        unique=False,
    )

    op.create_table(
        'workflow_event_log',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('event_type', sa.String(length=120), nullable=False),
        sa.Column('aggregate_type', sa.String(length=80), server_default='workflow_instance', nullable=False),
        sa.Column('aggregate_id', sa.UUID(), nullable=True),
        sa.Column('payload', postgresql.JSONB(), nullable=False),
        sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('published_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('consumed_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_workflow_event_log_type_date', 'workflow_event_log', ['event_type', 'occurred_at'], unique=False)
    op.create_index(
        'ix_workflow_event_log_aggregate',
        'workflow_event_log',
        ['aggregate_type', 'aggregate_id', 'occurred_at'],
        unique=False,
    )
    op.create_index(
        'ix_workflow_event_log_unpublished',
        'workflow_event_log',
        ['published_at', 'occurred_at'],
        unique=False,
    )

    op.drop_column('workflow_instances', 'metadata_json')


def downgrade() -> None:
    op.add_column('workflow_instances', sa.Column('metadata_json', postgresql.JSONB(), nullable=True))
    op.drop_index('ix_workflow_event_log_unpublished', table_name='workflow_event_log')
    op.drop_index('ix_workflow_event_log_aggregate', table_name='workflow_event_log')
    op.drop_index('ix_workflow_event_log_type_date', table_name='workflow_event_log')
    op.drop_table('workflow_event_log')
    op.drop_index('ix_workflow_transition_documents_transition', table_name='workflow_transition_documents')
    op.drop_table('workflow_transition_documents')

    op.add_column('workflow_transitions', sa.Column('reason', sa.Text(), nullable=True))
    op.execute('UPDATE workflow_transitions SET reason = observations WHERE reason IS NULL')
    op.drop_column('workflow_transitions', 'longitude')
    op.drop_column('workflow_transitions', 'latitude')
    op.drop_column('workflow_transitions', 'location_label')
    op.drop_column('workflow_transitions', 'observations')

    op.drop_index('ix_workflow_instances_subject', table_name='workflow_instances')
    op.drop_index('uq_workflow_instances_active_subject', table_name='workflow_instances')
    op.create_index(
        'uq_workflow_instances_active_lead',
        'workflow_instances',
        ['lead_id'],
        unique=True,
        postgresql_where=sa.text(
            "deleted_at IS NULL AND current_state NOT IN ('duat_issued', 'cancelled')"
        ),
    )

    op.drop_column('workflow_instances', 'context_json')
    op.drop_column('workflow_instances', 'version')
    op.drop_column('workflow_instances', 'subject_id')
    op.drop_column('workflow_instances', 'subject_type')
