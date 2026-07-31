"""Sync RBAC for settlement obligations module."""

from __future__ import annotations

from alembic import op

from app.core.rbac_sync import sync_rbac_catalog

revision = '037'
down_revision = '036'
branch_labels = None
depends_on = None


def upgrade() -> None:
    sync_rbac_catalog(op.get_bind())


def downgrade() -> None:
    pass
