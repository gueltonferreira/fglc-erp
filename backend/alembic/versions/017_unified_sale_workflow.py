"""Refactor workflow comercial — novos estados e migração de dados existentes.

Revision ID: 017
Revises: 016
"""

from typing import Sequence, Union

from alembic import op

revision: str = '017'
down_revision: Union[str, None] = '016'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Ordem antiga: lead → qualified → visit_scheduled → reservation → ...
# Ordem nova:   lead → visit_scheduled → visit_completed → qualified → reservation → ...
STATE_MAP = {
    'qualified': 'visit_completed',
    'in_payment': 'in_payment',
}

# Inserir payment_plan entre contract_signed e in_payment nos registos antigos
INSERT_PAYMENT_PLAN = """
UPDATE workflow_instances
SET current_state = 'payment_plan'
WHERE current_state = 'in_payment'
  AND deleted_at IS NULL
  AND EXISTS (
    SELECT 1 FROM contracts c
    WHERE c.workflow_instance_id = workflow_instances.id
      AND c.deleted_at IS NULL
      AND c.status = 'draft'
  );
"""


def upgrade() -> None:
    for old, new in STATE_MAP.items():
        op.execute(
            f"UPDATE workflow_instances SET current_state = '{new}' "
            f"WHERE current_state = '{old}' AND deleted_at IS NULL"
        )
        op.execute(
            f"UPDATE workflow_transitions SET from_state = '{new}' "
            f"WHERE from_state = '{old}'"
        )
        op.execute(
            f"UPDATE workflow_transitions SET to_state = '{new}' "
            f"WHERE to_state = '{old}'"
        )

    op.execute(INSERT_PAYMENT_PLAN)


def downgrade() -> None:
    pass
