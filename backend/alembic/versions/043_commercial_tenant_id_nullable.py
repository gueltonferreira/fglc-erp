"""Add nullable commercial tenant_id columns (Phase 3.6).

Schema-only. Does NOT backfill / fill tenant_id values.
Does NOT enable TENANT_ENFORCEMENT.
Reversible via downgrade (drops columns).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "043"
down_revision = "042"
branch_labels = None
depends_on = None

# In-scope commercial tables that lacked tenant_id (catalog class C).
TABLES: tuple[str, ...] = (
    "lots",
    "leads",
    "workflow_instances",
    "reservations",
    "contracts",
    "payments",
    "receipts",
    "documents",
    "commercial_contacts",
    "commercial_follow_ups",
    "commercial_agenda_events",
    "commercial_reminders",
    "development_maps",
    "receivables",
    "financial_events",
    "payment_allocations",
    "cash_sessions",
    "settlement_payments",
    "settlement_payment_attachments",
    "development_obligation_payments",
    "development_obligation_payment_attachments",
    "development_obligation_lot_events",
    "post_sale_services",
    "post_sale_charges",
    "post_sale_receipts",
    "sale_documentation_items",
    "sale_documentation_attachments",
    "sale_documentation_events",
    "workflow_transitions",
    "workflow_transition_documents",
    "workflow_event_log",
    "approval_requests",
    "approval_request_steps",
    "approval_decisions",
    "approval_executions",
    "audit_logs",
)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names(schema="public"))
    for table in TABLES:
        if table not in existing_tables:
            continue
        cols = {c["name"] for c in inspector.get_columns(table, schema="public")}
        if "tenant_id" in cols:
            continue
        op.add_column(
            table,
            sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
        )
        # Index only — no FK yet (avoids long locks / ordering issues during prep).
        # FK can be added after backfill in a later phase.
        idx = f"ix_{table}_tenant_id"
        existing_idx = {i["name"] for i in inspector.get_indexes(table, schema="public")}
        if idx not in existing_idx:
            op.create_index(idx, table, ["tenant_id"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names(schema="public"))
    for table in reversed(TABLES):
        if table not in existing_tables:
            continue
        cols = {c["name"] for c in inspector.get_columns(table, schema="public")}
        if "tenant_id" not in cols:
            continue
        idx = f"ix_{table}_tenant_id"
        existing_idx = {i["name"] for i in inspector.get_indexes(table, schema="public")}
        if idx in existing_idx:
            op.drop_index(idx, table_name=table)
        op.drop_column(table, "tenant_id")
