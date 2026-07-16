"""Approval Engine tables."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '025'
down_revision = '024'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'approval_operations',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('code', sa.String(80), nullable=False),
        sa.Column('name', sa.String(160), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('module', sa.String(60), nullable=False),
        sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('code', name='uq_approval_operations_code'),
    )
    op.create_index('ix_approval_operations_module', 'approval_operations', ['module', 'deleted_at'])
    op.create_index('ix_approval_operations_deleted_at', 'approval_operations', ['deleted_at'])

    op.create_table(
        'approval_escalation_paths',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('code', sa.String(80), nullable=False),
        sa.Column('name', sa.String(160), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('code', name='uq_approval_escalation_paths_code'),
    )

    op.create_table(
        'approval_escalation_levels',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('path_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('approval_escalation_paths.id', ondelete='CASCADE'), nullable=False),
        sa.Column('level_order', sa.Integer(), nullable=False),
        sa.Column('resolver_type', sa.String(30), nullable=False),
        sa.Column('resolver_value', sa.String(120), nullable=False),
        sa.Column('sla_minutes', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('path_id', 'level_order', name='uq_approval_escalation_level_order'),
    )
    op.create_index('ix_approval_escalation_levels_path', 'approval_escalation_levels', ['path_id', 'deleted_at'])

    op.create_table(
        'approval_policies',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('code', sa.String(80), nullable=False),
        sa.Column('name', sa.String(160), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('operation_code', sa.String(80), nullable=False),
        sa.Column('mode', sa.String(20), server_default='sequential', nullable=False),
        sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('priority', sa.Integer(), server_default='100', nullable=False),
        sa.Column('conditions', postgresql.JSONB(), nullable=True),
        sa.Column('required_approvals', sa.Integer(), server_default='1', nullable=False),
        sa.Column('sla_minutes', sa.Integer(), nullable=True),
        sa.Column('escalation_path_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('approval_escalation_paths.id', ondelete='SET NULL'), nullable=True),
        sa.Column('auto_execute', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('code', name='uq_approval_policies_code'),
    )
    op.create_index('ix_approval_policies_operation', 'approval_policies', ['operation_code', 'is_active', 'deleted_at'])

    op.create_table(
        'approval_policy_steps',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('policy_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('approval_policies.id', ondelete='CASCADE'), nullable=False),
        sa.Column('step_order', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(120), nullable=False),
        sa.Column('resolver_type', sa.String(30), nullable=False),
        sa.Column('resolver_value', sa.String(120), nullable=False),
        sa.Column('parallel_group', sa.Integer(), nullable=True),
        sa.Column('required_approvals', sa.Integer(), server_default='1', nullable=False),
        sa.Column('sla_minutes', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('policy_id', 'step_order', name='uq_approval_policy_step_order'),
    )
    op.create_index('ix_approval_policy_steps_policy', 'approval_policy_steps', ['policy_id', 'deleted_at'])

    op.create_table(
        'approval_delegations',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('from_user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('to_user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('starts_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('ends_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('reason', sa.String(255), nullable=True),
        sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_approval_delegations_from', 'approval_delegations', ['from_user_id', 'starts_at', 'ends_at', 'deleted_at'])
    op.create_index('ix_approval_delegations_to', 'approval_delegations', ['to_user_id', 'deleted_at'])

    op.create_table(
        'approval_requests',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('reference_number', sa.String(50), nullable=False),
        sa.Column('operation_code', sa.String(80), nullable=False),
        sa.Column('policy_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('approval_policies.id', ondelete='SET NULL'), nullable=True),
        sa.Column('subject_type', sa.String(80), nullable=False),
        sa.Column('subject_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('status', sa.String(30), server_default='pending', nullable=False),
        sa.Column('mode', sa.String(20), server_default='sequential', nullable=False),
        sa.Column('requested_by_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('payload', postgresql.JSONB(), nullable=True),
        sa.Column('context_snapshot', postgresql.JSONB(), nullable=True),
        sa.Column('current_step_order', sa.Integer(), server_default='1', nullable=False),
        sa.Column('escalation_level', sa.Integer(), server_default='0', nullable=False),
        sa.Column('sla_deadline_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('executed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('rejection_reason', sa.Text(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('amount', sa.Numeric(14, 2), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('reference_number', name='uq_approval_requests_reference'),
    )
    op.create_index('ix_approval_requests_status', 'approval_requests', ['status', 'deleted_at'])
    op.create_index('ix_approval_requests_operation', 'approval_requests', ['operation_code', 'deleted_at'])
    op.create_index('ix_approval_requests_requester', 'approval_requests', ['requested_by_id', 'deleted_at'])
    op.create_index('ix_approval_requests_subject', 'approval_requests', ['subject_type', 'subject_id'])

    op.create_table(
        'approval_request_steps',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('request_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('approval_requests.id', ondelete='CASCADE'), nullable=False),
        sa.Column('step_order', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(120), nullable=False),
        sa.Column('status', sa.String(30), server_default='pending', nullable=False),
        sa.Column('resolver_type', sa.String(30), nullable=False),
        sa.Column('resolver_value', sa.String(120), nullable=False),
        sa.Column('parallel_group', sa.Integer(), nullable=True),
        sa.Column('required_approvals', sa.Integer(), server_default='1', nullable=False),
        sa.Column('approval_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('assignee_user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('delegated_from_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('sla_deadline_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_approval_request_steps_request', 'approval_request_steps', ['request_id', 'status', 'deleted_at'])
    op.create_index('ix_approval_request_steps_assignee', 'approval_request_steps', ['assignee_user_id', 'status', 'deleted_at'])

    op.create_table(
        'approval_decisions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('request_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('approval_requests.id', ondelete='CASCADE'), nullable=False),
        sa.Column('step_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('approval_request_steps.id', ondelete='SET NULL'), nullable=True),
        sa.Column('actor_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('action', sa.String(30), nullable=False),
        sa.Column('comment', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_approval_decisions_request', 'approval_decisions', ['request_id', 'created_at'])

    op.create_table(
        'approval_executions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('request_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('approval_requests.id', ondelete='CASCADE'), nullable=False),
        sa.Column('executed_by_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('status', sa.String(30), server_default='success', nullable=False),
        sa.Column('result_payload', postgresql.JSONB(), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('request_id', name='uq_approval_executions_request'),
    )


def downgrade() -> None:
    op.drop_table('approval_executions')
    op.drop_table('approval_decisions')
    op.drop_table('approval_request_steps')
    op.drop_table('approval_requests')
    op.drop_table('approval_delegations')
    op.drop_table('approval_policy_steps')
    op.drop_table('approval_policies')
    op.drop_table('approval_escalation_levels')
    op.drop_table('approval_escalation_paths')
    op.drop_table('approval_operations')
