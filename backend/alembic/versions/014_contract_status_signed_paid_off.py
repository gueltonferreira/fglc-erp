"""align contract status check constraint with application

Revision ID: 014
Revises: 013
Create Date: 2026-07-08

O módulo de contratos usa os estados draft, signed, active, paid_off e cancelled.
A constraint original (migração 002) só permitia draft, active, completed, cancelled
e defaulted, causando IntegrityError ao assinar ou activar contratos.
"""

from typing import Sequence, Union

from alembic import op

revision: str = "014"
down_revision: Union[str, None] = "013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_NEW_STATUSES = "'draft', 'signed', 'active', 'paid_off', 'cancelled'"
_OLD_STATUSES = "'draft', 'active', 'completed', 'cancelled', 'defaulted'"


def upgrade() -> None:
    op.execute(
        """
        UPDATE contracts
        SET status = 'paid_off'
        WHERE status = 'completed'
        """
    )
    op.execute(
        """
        UPDATE contracts
        SET status = 'cancelled'
        WHERE status = 'defaulted'
        """
    )
    op.drop_constraint("ck_contracts_status", "contracts", type_="check")
    op.create_check_constraint(
        "ck_contracts_status",
        "contracts",
        f"status IN ({_NEW_STATUSES})",
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE contracts
        SET status = 'completed'
        WHERE status = 'paid_off'
        """
    )
    op.drop_constraint("ck_contracts_status", "contracts", type_="check")
    op.create_check_constraint(
        "ck_contracts_status",
        "contracts",
        f"status IN ({_OLD_STATUSES})",
    )
