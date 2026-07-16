"""Approval Engine production columns — entity/action, tokens, optimistic lock."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '026'
down_revision = '025'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'approval_requests',
        sa.Column('entity', sa.String(80), server_default='', nullable=False),
    )
    op.add_column(
        'approval_requests',
        sa.Column('action', sa.String(80), server_default='', nullable=False),
    )
    op.add_column(
        'approval_requests',
        sa.Column('request_metadata', postgresql.JSONB(), nullable=True),
    )
    op.add_column(
        'approval_requests',
        sa.Column('lock_version', sa.Integer(), server_default='1', nullable=False),
    )
    op.add_column(
        'approval_requests',
        sa.Column('approval_token', sa.String(64), nullable=True),
    )
    op.add_column(
        'approval_requests',
        sa.Column('token_expires_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        'approval_requests',
        sa.Column('idempotency_key', sa.String(120), nullable=True),
    )
    op.add_column(
        'approval_requests',
        sa.Column(
            'token_assignee_id',
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey('users.id', ondelete='SET NULL'),
            nullable=True,
        ),
    )

    op.execute(
        """
        UPDATE approval_requests
        SET
            entity = split_part(operation_code, '.', 1),
            action = CASE
                WHEN position('.' IN operation_code) > 0
                THEN split_part(operation_code, '.', 2)
                ELSE operation_code
            END
        """
    )

    op.alter_column('approval_requests', 'entity', server_default=None)
    op.alter_column('approval_requests', 'action', server_default=None)

    op.create_index(
        'ix_approval_requests_entity_action',
        'approval_requests',
        ['entity', 'action', 'deleted_at'],
    )
    op.create_index(
        'uq_approval_requests_approval_token',
        'approval_requests',
        ['approval_token'],
        unique=True,
        postgresql_where=sa.text('approval_token IS NOT NULL'),
    )
    op.create_index(
        'uq_approval_requests_idempotency_key',
        'approval_requests',
        ['idempotency_key'],
        unique=True,
        postgresql_where=sa.text('deleted_at IS NULL AND idempotency_key IS NOT NULL'),
    )

    op.add_column(
        'approval_request_steps',
        sa.Column('reassignment_count', sa.Integer(), server_default='0', nullable=False),
    )


def downgrade() -> None:
    op.drop_column('approval_request_steps', 'reassignment_count')
    op.drop_index('uq_approval_requests_idempotency_key', table_name='approval_requests')
    op.drop_index('uq_approval_requests_approval_token', table_name='approval_requests')
    op.drop_index('ix_approval_requests_entity_action', table_name='approval_requests')
    op.drop_column('approval_requests', 'token_assignee_id')
    op.drop_column('approval_requests', 'idempotency_key')
    op.drop_column('approval_requests', 'token_expires_at')
    op.drop_column('approval_requests', 'approval_token')
    op.drop_column('approval_requests', 'lock_version')
    op.drop_column('approval_requests', 'request_metadata')
    op.drop_column('approval_requests', 'action')
    op.drop_column('approval_requests', 'entity')
