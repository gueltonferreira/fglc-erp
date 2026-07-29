"""Tenant Management database model identity/RBAC/plans (Phase 2.2)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "039"
down_revision = "038"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── global_users ────────────────────────────────────────────────────────
    op.create_table(
        "global_users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("phone", sa.String(length=50), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="active"),
        sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failed_login_attempts", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("must_change_password", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("mfa_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("mfa_secret_enc", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("email", name="uq_global_users_email"),
        sa.CheckConstraint("status IN ('active','disabled')", name="ck_global_users_status_valid"),
    )
    op.create_index("ix_global_users_status_active_not_deleted", "global_users", ["status", "deleted_at"])

    # Normalize email (lowercase/trim) on write.
    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION global_users_normalize_email()
            RETURNS trigger AS $$
            BEGIN
              NEW.email := lower(trim(NEW.email));
              RETURN NEW;
            END;
            $$ LANGUAGE plpgsql;
            """
        )
    )
    op.execute(sa.text("DROP TRIGGER IF EXISTS trg_global_users_normalize_email ON global_users;"))
    op.execute(
        sa.text(
            """
            CREATE TRIGGER trg_global_users_normalize_email
            BEFORE INSERT OR UPDATE OF email ON global_users
            FOR EACH ROW
            EXECUTE FUNCTION global_users_normalize_email();
            """
        )
    )

    # ── tenant_memberships ─────────────────────────────────────────────────
    op.create_table(
        "tenant_memberships",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "global_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("global_users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="active"),
        sa.Column("is_owner", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("default_role_code", sa.String(length=64), nullable=True),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("invited_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("terminated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("tenant_id", "global_user_id", name="uq_tenant_memberships_tenant_user"),
        sa.CheckConstraint(
            "status IN ('invited','active','disabled')",
            name="ck_tenant_memberships_status_valid",
        ),
    )
    op.create_index("ix_tenant_memberships_tenant_id", "tenant_memberships", ["tenant_id"])
    op.execute(
        sa.text(
            """
            CREATE UNIQUE INDEX uq_tenant_memberships_primary_owner_per_tenant
            ON tenant_memberships (tenant_id)
            WHERE is_owner = true AND status = 'active' AND deleted_at IS NULL;
            """
        )
    )

    # ── tenant_invitations ─────────────────────────────────────────────────
    op.create_table(
        "tenant_invitations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("role_codes", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("token_hash", sa.String(length=255), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("invited_by_global_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default=sa.text("'pending'")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("token_hash", name="uq_tenant_invitations_token_hash"),
        sa.CheckConstraint(
            "status IN ('pending','accepted','expired','revoked')",
            name="ck_tenant_invitations_status_valid",
        ),
    )
    op.create_index("ix_tenant_invitations_tenant_id", "tenant_invitations", ["tenant_id"])
    op.create_index("ix_tenant_invitations_expires_at", "tenant_invitations", ["expires_at"])

    # ── tenant_roles ───────────────────────────────────────────────────────
    op.create_table(
        "tenant_roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_system", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("tenant_id", "code", name="uq_tenant_roles_tenant_code"),
    )
    op.create_index("ix_tenant_roles_tenant_id", "tenant_roles", ["tenant_id"])
    op.create_index("ix_tenant_roles_active", "tenant_roles", ["is_active", "deleted_at"])

    # ── tenant_permissions ────────────────────────────────────────────────
    op.create_table(
        "tenant_permissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("namespace", sa.String(length=64), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint(
            "tenant_id",
            "namespace",
            "code",
            name="uq_tenant_permissions_scope_code",
        ),
    )
    op.create_index("ix_tenant_permissions_tenant_id", "tenant_permissions", ["tenant_id"])
    op.create_index("ix_tenant_permissions_active", "tenant_permissions", ["is_active", "deleted_at"])

    # ── tenant_role_permissions ────────────────────────────────────────────
    op.create_table(
        "tenant_role_permissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_role_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenant_roles.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "tenant_permission_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenant_permissions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint(
            "tenant_role_id",
            "tenant_permission_id",
            name="uq_tenant_role_permissions_pair",
        ),
    )
    op.create_index("ix_tenant_role_permissions_role", "tenant_role_permissions", ["tenant_role_id"])
    op.create_index(
        "ix_tenant_role_permissions_permission",
        "tenant_role_permissions",
        ["tenant_permission_id"],
    )

    # Trigger: role/permission must belong to the same tenant.
    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION tenant_role_permissions_block_cross_tenant()
            RETURNS trigger AS $$
            DECLARE tr_tenant UUID;
            DECLARE tp_tenant UUID;
            BEGIN
              SELECT tenant_id INTO tr_tenant FROM tenant_roles WHERE id = NEW.tenant_role_id;
              SELECT tenant_id INTO tp_tenant FROM tenant_permissions WHERE id = NEW.tenant_permission_id;
              IF tr_tenant IS DISTINCT FROM tp_tenant THEN
                RAISE EXCEPTION 'tenant_role_permissions must reference same tenant';
              END IF;
              RETURN NEW;
            END;
            $$ LANGUAGE plpgsql;
            """
        )
    )
    op.execute(
        sa.text(
            "DROP TRIGGER IF EXISTS trg_tenant_role_permissions_block_cross_tenant ON tenant_role_permissions;"
        )
    )
    op.execute(
        sa.text(
            """
            CREATE TRIGGER trg_tenant_role_permissions_block_cross_tenant
            BEFORE INSERT OR UPDATE OF tenant_permission_id, tenant_role_id ON tenant_role_permissions
            FOR EACH ROW
            EXECUTE FUNCTION tenant_role_permissions_block_cross_tenant();
            """
        )
    )

    # ── membership_roles ───────────────────────────────────────────────────
    op.create_table(
        "membership_roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "membership_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenant_memberships.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "tenant_role_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenant_roles.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("membership_id", "tenant_role_id", name="uq_membership_roles_pair"),
    )
    op.create_index("ix_membership_roles_membership", "membership_roles", ["membership_id"])
    op.create_index("ix_membership_roles_role", "membership_roles", ["tenant_role_id"])

    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION membership_roles_block_cross_tenant()
            RETURNS trigger AS $$
            DECLARE m_tenant UUID;
            DECLARE r_tenant UUID;
            BEGIN
              SELECT tenant_id INTO m_tenant FROM tenant_memberships WHERE id = NEW.membership_id;
              SELECT tenant_id INTO r_tenant FROM tenant_roles WHERE id = NEW.tenant_role_id;
              IF m_tenant IS DISTINCT FROM r_tenant THEN
                RAISE EXCEPTION 'membership_roles must reference same tenant';
              END IF;
              RETURN NEW;
            END;
            $$ LANGUAGE plpgsql;
            """
        )
    )
    op.execute(sa.text("DROP TRIGGER IF EXISTS trg_membership_roles_block_cross_tenant ON membership_roles;"))
    op.execute(
        sa.text(
            """
            CREATE TRIGGER trg_membership_roles_block_cross_tenant
            BEFORE INSERT OR UPDATE OF tenant_role_id, membership_id ON membership_roles
            FOR EACH ROW
            EXECUTE FUNCTION membership_roles_block_cross_tenant();
            """
        )
    )

    # ── subscription plans ────────────────────────────────────────────────
    op.create_table(
        "subscription_plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("billing_interval", sa.String(length=32), nullable=False, server_default="monthly"),
        sa.Column("price", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="MZN"),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("status", sa.String(length=32), nullable=False, server_default=sa.text("'active'")),
        sa.Column("trial_days", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("code", name="uq_subscription_plans_code"),
    )
    op.create_index("ix_subscription_plans_status", "subscription_plans", ["is_public", "deleted_at"])

    op.create_table(
        "plan_features",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "plan_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("subscription_plans.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("feature_key", sa.String(length=120), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("configuration", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("plan_id", "feature_key", name="uq_plan_features_plan_feature_key"),
    )
    op.create_index("ix_plan_features_plan_id", "plan_features", ["plan_id"])

    op.create_table(
        "plan_limits",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "plan_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("subscription_plans.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("limit_key", sa.String(length=120), nullable=False),
        sa.Column("limit_value", sa.Numeric(24, 6), nullable=True),
        sa.Column("unit", sa.String(length=32), nullable=True),
        sa.Column("hard_limit", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("plan_id", "limit_key", name="uq_plan_limits_plan_limit_key"),
    )
    op.create_index("ix_plan_limits_plan_id", "plan_limits", ["plan_id"])

    op.create_table(
        "subscriptions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "plan_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("subscription_plans.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="trial"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("trial_ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("current_period_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("current_period_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancel_at_period_end", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("external_reference", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('trial','active','past_due','suspended','cancelled')",
            name="ck_subscriptions_status_valid",
        ),
    )
    op.create_index("ix_subscriptions_tenant_id", "subscriptions", ["tenant_id"])
    op.execute(
        sa.text(
            """
            CREATE UNIQUE INDEX uq_subscriptions_one_active_per_tenant
            ON subscriptions (tenant_id)
            WHERE status IN ('trial','active') AND deleted_at IS NULL;
            """
        )
    )

    op.create_table(
        "tenant_feature_overrides",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("feature_key", sa.String(length=120), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False, server_default=sa.text("'custom'")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("authorized_by_global_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint(
            "tenant_id",
            "feature_key",
            "source",
            name="uq_tenant_feature_overrides_scope_source",
        ),
    )
    op.create_index("ix_tenant_feature_overrides_tenant_id", "tenant_feature_overrides", ["tenant_id"])

    op.create_table(
        "tenant_limit_overrides",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("limit_key", sa.String(length=120), nullable=False),
        sa.Column("limit_value", sa.Numeric(24, 6), nullable=True),
        sa.Column("unit", sa.String(length=32), nullable=True),
        sa.Column("source", sa.String(length=32), nullable=False, server_default=sa.text("'custom'")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("authorized_by_global_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint(
            "tenant_id",
            "limit_key",
            "source",
            name="uq_tenant_limit_overrides_scope_source",
        ),
    )
    op.create_index("ix_tenant_limit_overrides_tenant_id", "tenant_limit_overrides", ["tenant_id"])


def downgrade() -> None:
    # Drop triggers first.
    op.execute(sa.text("DROP TRIGGER IF EXISTS trg_membership_roles_block_cross_tenant ON membership_roles;"))
    op.execute(sa.text("DROP TRIGGER IF EXISTS trg_tenant_role_permissions_block_cross_tenant ON tenant_role_permissions;"))
    op.execute(sa.text("DROP FUNCTION IF EXISTS membership_roles_block_cross_tenant();"))
    op.execute(sa.text("DROP FUNCTION IF EXISTS tenant_role_permissions_block_cross_tenant();"))
    op.execute(sa.text("DROP TRIGGER IF EXISTS trg_global_users_normalize_email ON global_users;"))
    op.execute(sa.text("DROP FUNCTION IF EXISTS global_users_normalize_email();"))

    # Drop tenant management / plans tables.
    op.drop_table("tenant_limit_overrides")
    op.drop_table("tenant_feature_overrides")
    op.drop_table("subscriptions")
    op.drop_table("plan_limits")
    op.drop_table("plan_features")
    op.drop_table("subscription_plans")

    op.drop_table("membership_roles")
    op.drop_table("tenant_role_permissions")
    op.drop_table("tenant_permissions")
    op.drop_table("tenant_roles")

    op.drop_table("tenant_invitations")
    op.drop_table("tenant_memberships")
    op.drop_table("global_users")

