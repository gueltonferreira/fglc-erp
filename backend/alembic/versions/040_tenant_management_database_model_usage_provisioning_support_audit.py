"""Tenant Management database model usage/provisioning/support/audit/security (Phase 2.2)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "040"
down_revision = "039"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── tenant_usage ────────────────────────────────────────────────────────
    op.create_table(
        "tenant_usage",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("metric_key", sa.String(length=120), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("quantity", sa.Numeric(24, 6), nullable=False),
        sa.Column("source", sa.String(length=64), nullable=True),
        sa.Column("last_calculated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint(
            "tenant_id",
            "metric_key",
            "period_start",
            name="uq_tenant_usage_scope_period",
        ),
        sa.CheckConstraint("quantity >= 0", name="ck_tenant_usage_quantity_non_negative"),
    )
    op.create_index("ix_tenant_usage_tenant_period_start", "tenant_usage", ["tenant_id", "period_start"])

    # ── tenant_provisioning_jobs ────────────────────────────────────────────
    op.create_table(
        "tenant_provisioning_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("job_type", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="queued"),
        sa.Column("idempotency_key", sa.String(length=255), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=True),
        sa.Column("current_step", sa.String(length=80), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default=sa.text("8")),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("idempotency_key", name="uq_tenant_provisioning_jobs_idempotency_key"),
        sa.CheckConstraint(
            "status IN ('queued','running','succeeded','failed','dead')",
            name="ck_tenant_provisioning_jobs_status_valid",
        ),
    )
    op.create_index("ix_tenant_provisioning_jobs_tenant_id", "tenant_provisioning_jobs", ["tenant_id"])
    op.create_index("ix_tenant_provisioning_jobs_status", "tenant_provisioning_jobs", ["status", "created_at"])

    # ── tenant_migration_statuses ──────────────────────────────────────────
    op.create_table(
        "tenant_migration_statuses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("migration_name", sa.String(length=200), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="queued"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("checksum", sa.String(length=128), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint(
            "tenant_id",
            "migration_name",
            name="uq_tenant_migration_status_scope",
        ),
        sa.CheckConstraint(
            "status IN ('queued','running','succeeded','failed')",
            name="ck_tenant_migration_status_valid",
        ),
    )
    op.create_index(
        "ix_tenant_migration_status_status_created_at",
        "tenant_migration_statuses",
        ["status", "created_at"],
    )

    # ── support_sessions ───────────────────────────────────────────────────
    op.create_table(
        "support_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "operator_global_user_id",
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
        sa.Column("ticket_reference", sa.String(length=160), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="active"),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("expires_at >= starts_at", name="ck_support_sessions_expires_after_starts"),
        sa.CheckConstraint(
            "status IN ('active','ended','expired')",
            name="ck_support_sessions_status_valid",
        ),
    )
    op.create_index("ix_support_sessions_operator_tenant", "support_sessions", ["operator_global_user_id", "tenant_id"])

    # Trigger: block ACTIVE sessions that are already expired.
    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION support_sessions_block_expired_active()
            RETURNS trigger AS $$
            BEGIN
              IF NEW.status = 'active' AND NEW.expires_at <= now() THEN
                RAISE EXCEPTION 'support session cannot be ACTIVE if already expired';
              END IF;
              RETURN NEW;
            END;
            $$ LANGUAGE plpgsql;
            """
        )
    )
    op.execute(sa.text("DROP TRIGGER IF EXISTS trg_support_sessions_block_expired_active ON support_sessions;"))
    op.execute(
        sa.text(
            """
            CREATE TRIGGER trg_support_sessions_block_expired_active
            BEFORE INSERT OR UPDATE OF status, expires_at ON support_sessions
            FOR EACH ROW
            EXECUTE FUNCTION support_sessions_block_expired_active();
            """
        )
    )

    # ── impersonation_sessions ─────────────────────────────────────────────
    op.create_table(
        "impersonation_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "support_session_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("support_sessions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "operator_global_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("global_users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("target_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("consent_policy_code", sa.String(length=80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("expires_at >= started_at", name="ck_impersonation_sessions_expires_after_started"),
    )
    # Keep model constraints about status; we add the same column in model only.
    # For this phase we don't store explicit status string (yet model expects it),
    # so schema sync would fail unless we add it. Add it now as a required field.
    op.add_column("impersonation_sessions", sa.Column("status", sa.String(length=20), nullable=False, server_default="active"))
    op.create_check_constraint(
        "ck_impersonation_sessions_status_valid",
        "impersonation_sessions",
        "status IN ('active','ended','expired')",
    )
    op.create_index("ix_impersonation_sessions_operator_tenant", "impersonation_sessions", ["operator_global_user_id", "tenant_id"])

    # Trigger: impersonation can only be ACTIVE with a valid ACTIVE support session.
    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION impersonation_sessions_block_if_support_invalid()
            RETURNS trigger AS $$
            DECLARE st_status TEXT;
            DECLARE st_expires_at TIMESTAMPTZ;
            BEGIN
              SELECT status, expires_at INTO st_status, st_expires_at
              FROM support_sessions WHERE id = NEW.support_session_id;
              IF st_status IS NULL THEN
                RAISE EXCEPTION 'support session is required';
              END IF;
              IF st_status <> 'active' OR st_expires_at <= now() THEN
                RAISE EXCEPTION 'impersonation session requires an active, non-expired support session';
              END IF;
              RETURN NEW;
            END;
            $$ LANGUAGE plpgsql;
            """
        )
    )
    op.execute(sa.text("DROP TRIGGER IF EXISTS trg_impersonation_sessions_block_if_support_invalid ON impersonation_sessions;"))
    op.execute(
        sa.text(
            """
            CREATE TRIGGER trg_impersonation_sessions_block_if_support_invalid
            BEFORE INSERT OR UPDATE OF support_session_id, status ON impersonation_sessions
            FOR EACH ROW
            EXECUTE FUNCTION impersonation_sessions_block_if_support_invalid();
            """
        )
    )

    # ── platform_audit_logs ─────────────────────────────────────────────────
    op.create_table(
        "platform_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_type", sa.String(length=40), nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("action", sa.String(length=120), nullable=False),
        sa.Column("resource_type", sa.String(length=80), nullable=False),
        sa.Column("resource_id", sa.String(length=200), nullable=True),
        sa.Column("request_id", sa.String(length=128), nullable=True),
        sa.Column("correlation_id", sa.String(length=128), nullable=True),
        sa.Column("source_ip", sa.String(length=45), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("before_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("after_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "support_session_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("support_sessions.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "impersonation_session_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("impersonation_sessions.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.CheckConstraint(
            "actor_type IN ('global_user','support_operator','platform')",
            name="ck_platform_audit_logs_actor_type_valid",
        ),
    )
    op.create_index("ix_platform_audit_logs_tenant_id", "platform_audit_logs", ["tenant_id"])
    op.create_index("ix_platform_audit_logs_request_id", "platform_audit_logs", ["request_id"])

    # Trigger: append-only (block UPDATE/DELETE).
    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION platform_audit_logs_block_update_delete()
            RETURNS trigger AS $$
            BEGIN
              RAISE EXCEPTION 'platform_audit_logs is append-only';
            END;
            $$ LANGUAGE plpgsql;
            """
        )
    )
    op.execute(sa.text("DROP TRIGGER IF EXISTS trg_platform_audit_logs_block_update ON platform_audit_logs;"))
    op.execute(
        sa.text(
            """
            CREATE TRIGGER trg_platform_audit_logs_block_update
            BEFORE UPDATE ON platform_audit_logs
            FOR EACH ROW
            EXECUTE FUNCTION platform_audit_logs_block_update_delete();
            """
        )
    )
    op.execute(sa.text("DROP TRIGGER IF EXISTS trg_platform_audit_logs_block_delete ON platform_audit_logs;"))
    op.execute(
        sa.text(
            """
            CREATE TRIGGER trg_platform_audit_logs_block_delete
            BEFORE DELETE ON platform_audit_logs
            FOR EACH ROW
            EXECUTE FUNCTION platform_audit_logs_block_update_delete();
            """
        )
    )

    # ── security_events ────────────────────────────────────────────────────
    op.create_table(
        "security_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("event_type", sa.String(length=120), nullable=False),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("request_id", sa.String(length=128), nullable=True),
        sa.Column("detected_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata_sanitized", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "severity IN ('info','warning','high','critical')",
            name="ck_security_events_severity_valid",
        ),
    )
    op.create_index("ix_security_events_tenant_id", "security_events", ["tenant_id"])
    op.create_index("ix_security_events_request_id", "security_events", ["request_id"])


def downgrade() -> None:
    op.execute(sa.text("DROP TRIGGER IF EXISTS trg_impersonation_sessions_block_if_support_invalid ON impersonation_sessions;"))
    op.execute(sa.text("DROP FUNCTION IF EXISTS impersonation_sessions_block_if_support_invalid();"))

    op.execute(sa.text("DROP TRIGGER IF EXISTS trg_support_sessions_block_expired_active ON support_sessions;"))
    op.execute(sa.text("DROP FUNCTION IF EXISTS support_sessions_block_expired_active();"))

    op.execute(sa.text("DROP TRIGGER IF EXISTS trg_platform_audit_logs_block_delete ON platform_audit_logs;"))
    op.execute(sa.text("DROP TRIGGER IF EXISTS trg_platform_audit_logs_block_update ON platform_audit_logs;"))
    op.execute(sa.text("DROP FUNCTION IF EXISTS platform_audit_logs_block_update_delete();"))

    op.drop_table("security_events")
    op.drop_table("platform_audit_logs")
    op.drop_table("impersonation_sessions")
    op.drop_table("support_sessions")
    op.drop_table("tenant_migration_statuses")
    op.drop_table("tenant_provisioning_jobs")
    op.drop_table("tenant_usage")

