"""Drop obsolete global UNIQUEs left after multi-tenant migration 029.

Root cause: migration 029 created tenant-scoped uniques but dropped the wrong
constraint names (`clients_client_number_key` / `developments_code_key`) instead
of the Alembic-named globals from 002 (`uq_clients_client_number`,
`uq_developments_code`). Dual uniqueness blocked tenant-scoped numbering and
soft-delete reuse collisions at the global layer.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = '031'
down_revision = '030'
branch_labels = None
depends_on = None


def _drop_unique_if_exists(table: str, *names: str) -> None:
    for name in names:
        op.execute(sa.text(f'ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {name}'))
        op.execute(sa.text(f'DROP INDEX IF EXISTS {name}'))


def upgrade() -> None:
    _drop_unique_if_exists('clients', 'uq_clients_client_number', 'clients_client_number_key')
    _drop_unique_if_exists('developments', 'uq_developments_code', 'developments_code_key')
    # Ensure non-unique lookup indexes remain (tenant uniqueness is authoritative).
    op.execute(sa.text('CREATE INDEX IF NOT EXISTS ix_clients_client_number ON clients (client_number)'))
    op.execute(sa.text('CREATE INDEX IF NOT EXISTS ix_developments_code ON developments (code)'))


def downgrade() -> None:
    # Recreate legacy global uniqueness only if tenant rows do not conflict.
    op.execute(
        sa.text(
            """
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint WHERE conname = 'uq_clients_client_number'
                ) THEN
                    ALTER TABLE clients ADD CONSTRAINT uq_clients_client_number UNIQUE (client_number);
                END IF;
                IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint WHERE conname = 'uq_developments_code'
                ) THEN
                    ALTER TABLE developments ADD CONSTRAINT uq_developments_code UNIQUE (code);
                END IF;
            END $$;
            """
        )
    )
