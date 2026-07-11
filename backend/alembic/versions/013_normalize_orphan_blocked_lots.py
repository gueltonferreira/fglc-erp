"""normalize orphan blocked lots

Revision ID: 013
Revises: 012
Create Date: 2026-07-08

Corrige dados inconsistentes em que lotes ficaram com estado `blocked`
sem qualquer vínculo de negócio (workflow, reserva ou contrato).
Esses lotes nunca poderiam ser seleccionados no workflow de vendas,
apesar de estarem livres para associação.
"""

from typing import Sequence, Union

from alembic import op

revision: str = "013"
down_revision: Union[str, None] = "012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE lots
        SET status = 'available'
        WHERE status = 'blocked'
          AND deleted_at IS NULL
          AND NOT EXISTS (
              SELECT 1
              FROM workflow_instances wi
              WHERE wi.lot_id = lots.id
                AND wi.deleted_at IS NULL
          )
          AND NOT EXISTS (
              SELECT 1
              FROM reservations r
              WHERE r.lot_id = lots.id
                AND r.deleted_at IS NULL
          )
          AND NOT EXISTS (
              SELECT 1
              FROM contracts c
              WHERE c.lot_id = lots.id
                AND c.deleted_at IS NULL
          )
        """
    )


def downgrade() -> None:
    # Não é possível reconstruir com segurança quais lotes estavam
    # bloqueados antes da normalização.
    pass
