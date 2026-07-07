"""feature 001 sale contract link

Revision ID: 009
Revises: 008
Create Date: 2026-07-02

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '009'
down_revision: Union[str, None] = '008'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'contracts',
        sa.Column('workflow_instance_id', postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        'contracts',
        sa.Column('sale_modality', sa.String(length=30), server_default='installment', nullable=False),
    )
    op.create_foreign_key(
        'fk_contracts_workflow_instance_id',
        'contracts',
        'workflow_instances',
        ['workflow_instance_id'],
        ['id'],
        ondelete='RESTRICT',
    )
    op.create_index(
        'ix_contracts_workflow_instance_id',
        'contracts',
        ['workflow_instance_id'],
        unique=True,
    )

    op.add_column(
        'workflow_instances',
        sa.Column('contract_id', postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        'fk_workflow_instances_contract_id',
        'workflow_instances',
        'contracts',
        ['contract_id'],
        ['id'],
        ondelete='SET NULL',
    )
    op.create_index(
        'ix_workflow_instances_contract_id',
        'workflow_instances',
        ['contract_id'],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index('ix_workflow_instances_contract_id', table_name='workflow_instances')
    op.drop_constraint('fk_workflow_instances_contract_id', 'workflow_instances', type_='foreignkey')
    op.drop_column('workflow_instances', 'contract_id')

    op.drop_index('ix_contracts_workflow_instance_id', table_name='contracts')
    op.drop_constraint('fk_contracts_workflow_instance_id', 'contracts', type_='foreignkey')
    op.drop_column('contracts', 'sale_modality')
    op.drop_column('contracts', 'workflow_instance_id')
