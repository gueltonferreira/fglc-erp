"""add lot type

Revision ID: 005
Revises: 004
Create Date: 2026-07-02

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "005"
down_revision: Union[str, None] = "004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "lots",
        sa.Column("lot_type", sa.String(length=50), server_default="residential", nullable=False),
    )
    op.create_index("ix_lots_development_type_status", "lots", ["development_id", "lot_type", "status"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_lots_development_type_status", table_name="lots")
    op.drop_column("lots", "lot_type")
