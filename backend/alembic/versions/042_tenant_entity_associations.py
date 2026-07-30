"""Tenant entity associations table (Phase 2.4 — migration preparation)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "042"
down_revision = "041"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tenant_entity_associations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("legacy_source", sa.String(length=64), nullable=False, server_default="fglc"),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="planned"),
        sa.Column("association_method", sa.String(length=64), nullable=True),
        sa.Column("planned_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("planned_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint(
            "legacy_source",
            "entity_type",
            "entity_id",
            name="uq_tenant_entity_associations_source_type_id",
        ),
        sa.CheckConstraint(
            "status IN ('planned', 'verified', 'superseded')",
            name="ck_tenant_entity_associations_status_valid",
        ),
    )
    op.create_index(
        "ix_tenant_entity_associations_tenant_id",
        "tenant_entity_associations",
        ["tenant_id"],
    )
    op.create_index(
        "ix_tenant_entity_associations_entity_type",
        "tenant_entity_associations",
        ["entity_type"],
    )


def downgrade() -> None:
    op.drop_table("tenant_entity_associations")
