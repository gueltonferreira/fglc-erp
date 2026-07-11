"""default country Moçambique

Revision ID: 015
Revises: 014
Create Date: 2026-07-09

Alinha o país por omissão na base de dados com a internacionalização
do sistema para Moçambique.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '015'
down_revision: Union[str, None] = '014'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("UPDATE developments SET country = 'Moçambique' WHERE country = 'Angola'")
    op.execute("UPDATE clients SET country = 'Moçambique' WHERE country = 'Angola'")
    op.alter_column(
        'developments',
        'country',
        server_default='Moçambique',
        existing_type=sa.String(length=120),
        existing_nullable=False,
    )
    op.alter_column(
        'clients',
        'country',
        server_default='Moçambique',
        existing_type=sa.String(length=120),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.execute("UPDATE developments SET country = 'Angola' WHERE country = 'Moçambique'")
    op.execute("UPDATE clients SET country = 'Angola' WHERE country = 'Moçambique'")
    op.alter_column(
        'developments',
        'country',
        server_default='Angola',
        existing_type=sa.String(length=120),
        existing_nullable=False,
    )
    op.alter_column(
        'clients',
        'country',
        server_default='Angola',
        existing_type=sa.String(length=120),
        existing_nullable=False,
    )
