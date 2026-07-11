"""Sincroniza o catálogo RBAC completo de forma idempotente.

Revision ID: 021
Revises: 020
"""

from typing import Sequence, Union

from alembic import op

from app.core.rbac_sync import sync_rbac_catalog

revision: str = '021'
down_revision: Union[str, None] = '020'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    sync_rbac_catalog(op.get_bind())


def downgrade() -> None:
    pass
