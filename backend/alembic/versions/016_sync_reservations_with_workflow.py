"""sync reservations with workflow and reserved lots

Revision ID: 016
Revises: 015
Create Date: 2026-07-09

Corrige inconsistências em que lotes ficaram com estado `reserved` (via fluxo
de venda) sem registo correspondente na tabela `reservations`, e normaliza
lotes reservados órfãos sem negócio nem reserva activa.
"""

from typing import Sequence, Union

from alembic import op

revision: str = '016'
down_revision: Union[str, None] = '015'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        WITH pending AS (
            SELECT
                wi.id AS workflow_id,
                wi.client_id,
                wi.lot_id,
                wi.lead_id,
                COALESCE(wi.owner_id, wi.started_by_id) AS seller_id,
                ROW_NUMBER() OVER (ORDER BY wi.created_at, wi.id) AS rn
            FROM workflow_instances wi
            WHERE wi.current_state = 'reservation'
              AND wi.deleted_at IS NULL
              AND wi.lot_id IS NOT NULL
              AND wi.client_id IS NOT NULL
              AND NOT EXISTS (
                  SELECT 1
                  FROM reservations r
                  WHERE r.deleted_at IS NULL
                    AND r.status = 'active'
                    AND (
                        r.workflow_instance_id = wi.id
                        OR r.lot_id = wi.lot_id
                    )
              )
        ),
        base AS (
            SELECT COUNT(*)::int AS cnt FROM reservations
        )
        INSERT INTO reservations (
            id,
            reservation_number,
            client_id,
            lot_id,
            lead_id,
            workflow_instance_id,
            seller_id,
            status,
            notes,
            created_at,
            updated_at
        )
        SELECT
            gen_random_uuid(),
            'RES-' || LPAD((base.cnt + pending.rn)::text, 4, '0'),
            pending.client_id,
            pending.lot_id,
            pending.lead_id,
            pending.workflow_id,
            pending.seller_id,
            'active',
            'Reserva criada por sincronização de dados (migração 016).',
            NOW(),
            NOW()
        FROM pending
        CROSS JOIN base
        """
    )

    op.execute(
        """
        UPDATE lots
        SET status = 'available'
        WHERE status = 'reserved'
          AND deleted_at IS NULL
          AND NOT EXISTS (
              SELECT 1
              FROM reservations r
              WHERE r.lot_id = lots.id
                AND r.deleted_at IS NULL
                AND r.status = 'active'
          )
          AND NOT EXISTS (
              SELECT 1
              FROM workflow_instances wi
              WHERE wi.lot_id = lots.id
                AND wi.deleted_at IS NULL
                AND wi.current_state NOT IN ('cancelled', 'completed')
                AND wi.current_state IN (
                    'reservation',
                    'entrada_recebida',
                    'contract_signed',
                    'in_payment'
                )
          )
        """
    )


def downgrade() -> None:
    # Não é possível distinguir com segurança reservas criadas pela migração
    # das criadas manualmente após o upgrade.
    pass
