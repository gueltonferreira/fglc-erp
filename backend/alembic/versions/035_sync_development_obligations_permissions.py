"""Sync RBAC for development financial obligations."""

from __future__ import annotations

from alembic import op

from app.core.rbac_sync import sync_rbac_catalog

revision = '035'
down_revision = '034'
branch_labels = None
depends_on = None


def upgrade() -> None:
    sync_rbac_catalog(op.get_bind())


def downgrade() -> None:
    pass
