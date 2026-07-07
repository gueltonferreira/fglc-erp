"""allow in_payment status on lots

Revision ID: 012
Revises: 011
Create Date: 2026-07-02

O motor de workflow de venda (SaleLotLotSyncEffect) grava lot.status = 'in_payment'
nos estados entrada_recebida / contract_signed / in_payment. A constraint original
(migração 002) não permitia esse valor, causando IntegrityError ao avançar a venda.

"""
from typing import Sequence, Union

from alembic import op

revision: str = "012"
down_revision: Union[str, None] = "011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_NEW_STATUSES = "'available', 'reserved', 'in_payment', 'sold', 'blocked', 'cancelled'"
_OLD_STATUSES = "'available', 'reserved', 'sold', 'blocked', 'cancelled'"


def upgrade() -> None:
    op.drop_constraint("ck_lots_status", "lots", type_="check")
    op.create_check_constraint("ck_lots_status", "lots", f"status IN ({_NEW_STATUSES})")


def downgrade() -> None:
    op.drop_constraint("ck_lots_status", "lots", type_="check")
    op.create_check_constraint("ck_lots_status", "lots", f"status IN ({_OLD_STATUSES})")
