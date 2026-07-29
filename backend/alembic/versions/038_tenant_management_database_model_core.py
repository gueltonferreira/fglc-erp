"""Tenant Management database model core (Phase 2.2).

Creates/extends platform tables required for tenant management:
- tenants: status/public_id + related metadata fields
- tenant_domains
- tenant_branding
- tenant_settings
- tenant_status_history
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "038"
down_revision = "037"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── tenants ─────────────────────────────────────────────────────────────
    op.add_column(
        "tenants",
        sa.Column(
            "legal_name",
            sa.String(length=200),
            nullable=False,
            server_default="FGLC Grupo",
        ),
    )
    op.add_column(
        "tenants",
        sa.Column(
            "public_id",
            sa.String(length=32),
            nullable=False,
            # Must be unique per existing row when column is added on databases
            # that already contain multiple tenants.
            server_default=sa.text("left(replace(gen_random_uuid()::text,'-',''),32)"),
        ),
    )
    op.add_column(
        "tenants",
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="ACTIVE",
        ),
    )
    op.add_column(
        "tenants",
        sa.Column("country_code", sa.String(length=4), nullable=False, server_default="MZ"),
    )
    op.add_column(
        "tenants",
        sa.Column("timezone", sa.String(length=64), nullable=False, server_default="UTC"),
    )
    op.add_column(
        "tenants",
        sa.Column("locale", sa.String(length=16), nullable=False, server_default="pt"),
    )
    op.add_column(
        "tenants",
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="MZN"),
    )

    op.add_column("tenants", sa.Column("plan_id", postgresql.UUID(as_uuid=True), nullable=True))

    op.add_column("tenants", sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("tenants", sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("tenants", sa.Column("terminated_at", sa.DateTime(timezone=True), nullable=True))

    op.add_column("tenants", sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column("tenants", sa.Column("version", sa.Integer(), nullable=False, server_default="0"))

    op.create_unique_constraint("uq_tenants_public_id", "tenants", ["public_id"])
    op.create_check_constraint(
        "ck_tenants_status_valid",
        "tenants",
        "status IN ('DRAFT','PROVISIONING','TRIAL','ACTIVE','PAST_DUE','SUSPENDED','TERMINATING','TERMINATED','FAILED_PROVISIONING')",
    )
    op.create_check_constraint(
        "ck_tenants_terminated_requires_terminated_at",
        "tenants",
        "status <> 'TERMINATED' OR terminated_at IS NOT NULL",
    )
    op.create_check_constraint(
        "ck_tenants_suspended_requires_suspended_at",
        "tenants",
        "status <> 'SUSPENDED' OR suspended_at IS NOT NULL",
    )
    op.create_index("ix_tenants_public_id", "tenants", ["public_id"])

    # Trigger: once terminated, you can't go back to ACTIVE directly.
    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION tenants_block_terminated_to_active()
            RETURNS trigger AS $$
            BEGIN
              IF OLD.status = 'TERMINATED' AND NEW.status = 'ACTIVE' THEN
                RAISE EXCEPTION 'tenant status cannot change from TERMINATED to ACTIVE';
              END IF;
              RETURN NEW;
            END;
            $$ LANGUAGE plpgsql;
            """
        )
    )
    op.execute(sa.text("DROP TRIGGER IF EXISTS trg_tenants_block_terminated_to_active ON tenants;"))
    op.execute(
        sa.text(
            """
            CREATE TRIGGER trg_tenants_block_terminated_to_active
            BEFORE UPDATE OF status ON tenants
            FOR EACH ROW
            EXECUTE FUNCTION tenants_block_terminated_to_active();
            """
        )
    )

    # Ensure bootstrap tenant row is consistent with checks.
    op.execute(
        sa.text(
            """
            UPDATE tenants
            SET activated_at = COALESCE(activated_at, now()),
                public_id = COALESCE(public_id, 'fglc')
            WHERE slug = 'fglc';
            """
        )
    )

    # ── tenant_domains ──────────────────────────────────────────────────────
    op.create_table(
        "tenant_domains",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("host", sa.String(length=255), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False, server_default="subdomain"),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "verification_status",
            sa.String(length=32),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("dns_txt_token", sa.String(length=128), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "ssl_status",
            sa.String(length=20),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("certificate_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("host", name="uq_tenant_domains_host"),
        sa.CheckConstraint("kind IN ('subdomain','custom')", name="ck_tenant_domains_kind"),
        sa.CheckConstraint(
            "ssl_status IN ('pending','active','error')",
            name="ck_tenant_domains_ssl_status",
        ),
        sa.CheckConstraint(
            "verification_status IN ('pending','verified','error')",
            name="ck_tenant_domains_verification_status",
        ),
    )
    op.create_index("ix_tenant_domains_host", "tenant_domains", ["host"])
    op.create_index("ix_tenant_domains_tenant_primary", "tenant_domains", ["tenant_id", "is_primary"])
    op.execute(
        sa.text(
            """
            CREATE UNIQUE INDEX uq_tenant_domains_primary_per_tenant
            ON tenant_domains (tenant_id)
            WHERE is_primary = true AND deleted_at IS NULL;
            """
        )
    )

    # Host normalization + minimal validation.
    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION tenant_domains_normalize_and_validate_host()
            RETURNS trigger AS $$
            BEGIN
              NEW.host := lower(trim(NEW.host));
              IF NEW.host LIKE '%://%' THEN
                RAISE EXCEPTION 'domain host must not include scheme';
              END IF;
              IF NEW.host LIKE '%/%' THEN
                RAISE EXCEPTION 'domain host must not include path';
              END IF;
              IF NEW.host LIKE '%:%' THEN
                RAISE EXCEPTION 'domain host must not include ports';
              END IF;
              RETURN NEW;
            END;
            $$ LANGUAGE plpgsql;
            """
        )
    )
    op.execute(
        sa.text("DROP TRIGGER IF EXISTS trg_tenant_domains_normalize_and_validate_host ON tenant_domains;")
    )
    op.execute(
        sa.text(
            """
            CREATE TRIGGER trg_tenant_domains_normalize_and_validate_host
            BEFORE INSERT OR UPDATE OF host ON tenant_domains
            FOR EACH ROW
            EXECUTE FUNCTION tenant_domains_normalize_and_validate_host();
            """
        )
    )

    # ── tenant_branding ────────────────────────────────────────────────────
    op.create_table(
        "tenant_branding",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("product_name", sa.String(length=120), nullable=True),
        sa.Column("logo_url", sa.String(length=500), nullable=True),
        sa.Column("favicon_url", sa.String(length=500), nullable=True),
        sa.Column("primary_color", sa.String(length=20), nullable=True),
        sa.Column("secondary_color", sa.String(length=20), nullable=True),
        sa.Column("accent_color", sa.String(length=20), nullable=True),
        sa.Column("support_email", sa.String(length=255), nullable=True),
        sa.Column("footer_text", sa.Text(), nullable=True),
        sa.Column("login_background_url", sa.String(length=500), nullable=True),
        sa.Column("email_template_config_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("email_template_config", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("tenant_id", name="uq_tenant_branding_tenant"),
    )
    op.create_index("ix_tenant_branding_tenant_id", "tenant_branding", ["tenant_id"])

    # ── tenant_settings ────────────────────────────────────────────────────
    op.create_table(
        "tenant_settings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("modules_enabled", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("tax_configuration", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("numbering_configuration", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("datetime_formats", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("currency_formatting", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("document_prefixes", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("default_language", sa.String(length=24), nullable=True),
        sa.Column("timezone", sa.String(length=64), nullable=True),
        sa.Column("business_rules_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("business_rules", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("data_retention", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("tenant_id", name="uq_tenant_settings_tenant"),
    )
    op.create_index("ix_tenant_settings_tenant_id", "tenant_settings", ["tenant_id"])

    # ── tenant_status_history ─────────────────────────────────────────────
    op.create_table(
        "tenant_status_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("from_status", sa.String(length=32), nullable=False),
        sa.Column("to_status", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("actor_global_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_role", sa.String(length=64), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "from_status IN ('DRAFT','PROVISIONING','TRIAL','ACTIVE','PAST_DUE','SUSPENDED','TERMINATING','TERMINATED','FAILED_PROVISIONING')",
            name="ck_tenant_status_history_from_status_valid",
        ),
        sa.CheckConstraint(
            "to_status IN ('DRAFT','PROVISIONING','TRIAL','ACTIVE','PAST_DUE','SUSPENDED','TERMINATING','TERMINATED','FAILED_PROVISIONING')",
            name="ck_tenant_status_history_to_status_valid",
        ),
    )
    op.create_index("ix_tenant_status_history_tenant_id", "tenant_status_history", ["tenant_id"])


def downgrade() -> None:
    # Drop triggers/functions first.
    op.execute(sa.text("DROP TRIGGER IF EXISTS trg_tenants_block_terminated_to_active ON tenants;"))
    op.execute(sa.text("DROP FUNCTION IF EXISTS tenants_block_terminated_to_active();"))

    # Drop tenant domain normalization trigger/function
    op.execute(sa.text("DROP TRIGGER IF EXISTS trg_tenant_domains_normalize_and_validate_host ON tenant_domains;"))
    op.execute(sa.text("DROP FUNCTION IF EXISTS tenant_domains_normalize_and_validate_host();"))

    # Drop platform tables
    op.drop_table("tenant_status_history")
    op.drop_table("tenant_settings")
    op.drop_table("tenant_branding")
    op.drop_table("tenant_domains")

    # Remove tenant check constraints and columns.
    op.drop_index("ix_tenants_public_id", table_name="tenants")
    op.drop_constraint("ck_tenants_suspended_requires_suspended_at", "tenants", type_="check")
    op.drop_constraint("ck_tenants_terminated_requires_terminated_at", "tenants", type_="check")
    op.drop_constraint("ck_tenants_status_valid", "tenants", type_="check")
    op.drop_constraint("uq_tenants_public_id", "tenants", type_="unique")

    op.drop_column("tenants", "version")
    op.drop_column("tenants", "metadata")
    op.drop_column("tenants", "terminated_at")
    op.drop_column("tenants", "suspended_at")
    op.drop_column("tenants", "activated_at")
    op.drop_column("tenants", "plan_id")
    op.drop_column("tenants", "currency")
    op.drop_column("tenants", "locale")
    op.drop_column("tenants", "timezone")
    op.drop_column("tenants", "country_code")
    op.drop_column("tenants", "status")
    op.drop_column("tenants", "public_id")
    op.drop_column("tenants", "legal_name")

