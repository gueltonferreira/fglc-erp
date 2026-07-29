"""Legacy identity link table (Phase 2.3)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "041"
down_revision = "040"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "legacy_identity_links",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("legacy_source", sa.String(length=64), nullable=False),
        sa.Column("legacy_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "global_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("global_users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="active"),
        sa.Column("linked_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("linked_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("legacy_source", "legacy_user_id", name="uq_legacy_identity_links_source_user"),
        sa.CheckConstraint(
            "status IN ('active', 'inactive', 'superseded')",
            name="ck_legacy_identity_links_status_valid",
        ),
    )
    op.create_index("ix_legacy_identity_links_global_user_id", "legacy_identity_links", ["global_user_id"])
    op.create_index("ix_legacy_identity_links_tenant_id", "legacy_identity_links", ["tenant_id"])


def downgrade() -> None:
    op.drop_table("legacy_identity_links")
