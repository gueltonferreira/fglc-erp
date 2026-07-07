"""soft delete indexes and normalization

Revision ID: 004
Revises: 003
Create Date: 2026-07-02

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


TABLES_WITH_SOFT_DELETE = (
    "users",
    "roles",
    "role_permissions",
    "permissions",
    "user_permissions",
    "developments",
    "clients",
    "lots",
    "contracts",
    "payments",
    "receipts",
    "documents",
    "audit_logs",
)

INDEXES = (
    ("ix_users_active_not_deleted", "users", ("is_active", "deleted_at"), False),
    ("ix_users_role_active", "users", ("role_id", "is_active"), False),
    ("ix_roles_active_not_deleted", "roles", ("is_active", "deleted_at"), False),
    ("ix_role_permissions_permission_role", "role_permissions", ("permission_id", "role_id"), False),
    ("ix_permissions_module_active", "permissions", ("module", "is_active", "deleted_at"), False),
    ("ix_user_permissions_permission_user", "user_permissions", ("permission_id", "user_id"), False),
    ("ix_developments_status_active", "developments", ("status", "is_active", "deleted_at"), False),
    ("ix_developments_location", "developments", ("province", "city"), False),
    ("ix_clients_name_active", "clients", ("full_name", "is_active", "deleted_at"), False),
    ("ix_clients_identity", "clients", ("document_type", "document_number"), False),
    ("ix_lots_development_status", "lots", ("development_id", "status", "deleted_at"), False),
    ("ix_lots_development_block", "lots", ("development_id", "block", "lot_number"), False),
    ("ix_contracts_client_status", "contracts", ("client_id", "status", "deleted_at"), False),
    ("ix_contracts_lot_status", "contracts", ("lot_id", "status", "deleted_at"), False),
    ("ix_contracts_seller_date", "contracts", ("seller_id", "contract_date"), False),
    ("ix_payments_contract_status_due", "payments", ("contract_id", "status", "due_date", "deleted_at"), False),
    ("ix_payments_paid_at", "payments", ("paid_at",), False),
    ("ix_payments_bank_reference", "payments", ("bank_reference",), False),
    ("ix_receipts_payment_status", "receipts", ("payment_id", "status", "deleted_at"), False),
    ("ix_receipts_issued_at", "receipts", ("issued_at",), False),
    ("ix_documents_type_active", "documents", ("document_type", "is_active", "deleted_at"), False),
    ("ix_documents_checksum", "documents", ("checksum",), False),
    ("ix_audit_logs_user_created", "audit_logs", ("user_id", "created_at"), False),
    ("ix_audit_logs_action_created", "audit_logs", ("action", "created_at"), False),
    ("ix_audit_logs_entity_created", "audit_logs", ("entity_name", "entity_id", "created_at"), False),
)


def add_deleted_at(table_name: str) -> None:
    op.add_column(table_name, sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index(f"ix_{table_name}_deleted_at", table_name, ["deleted_at"], unique=False)


def drop_deleted_at(table_name: str) -> None:
    op.drop_index(f"ix_{table_name}_deleted_at", table_name=table_name)
    op.drop_column(table_name, "deleted_at")


def create_indexes() -> None:
    for name, table_name, columns, unique in INDEXES:
        op.create_index(name, table_name, list(columns), unique=unique)


def drop_indexes() -> None:
    for name, table_name, _, _ in reversed(INDEXES):
        op.drop_index(name, table_name=table_name)


def upgrade() -> None:
    for table_name in TABLES_WITH_SOFT_DELETE:
        add_deleted_at(table_name)

    op.add_column(
        "audit_logs",
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )

    op.create_check_constraint(
        "ck_documents_single_owner",
        "documents",
        "num_nonnulls(development_id, client_id, lot_id, contract_id, payment_id, receipt_id) = 1",
    )

    create_indexes()


def downgrade() -> None:
    drop_indexes()

    op.drop_constraint("ck_documents_single_owner", "documents", type_="check")
    op.drop_column("audit_logs", "updated_at")

    for table_name in reversed(TABLES_WITH_SOFT_DELETE):
        drop_deleted_at(table_name)
