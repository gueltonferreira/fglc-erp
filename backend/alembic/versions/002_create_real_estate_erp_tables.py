"""create real estate erp tables

Revision ID: 002
Revises: 001
Create Date: 2026-07-02

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def uuid_column() -> sa.Column:
    return sa.Column(
        "id",
        postgresql.UUID(as_uuid=True),
        server_default=sa.text("gen_random_uuid()"),
        nullable=False,
    )


def timestamp_columns() -> tuple[sa.Column, sa.Column]:
    return (
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS "pgcrypto"')

    op.create_table(
        "permissions",
        uuid_column(),
        sa.Column("code", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("module", sa.String(length=100), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        *timestamp_columns(),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code", name="uq_permissions_code"),
    )
    op.create_index(op.f("ix_permissions_code"), "permissions", ["code"], unique=True)
    op.create_index("ix_permissions_module", "permissions", ["module"], unique=False)

    op.create_table(
        "developments",
        uuid_column(),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("address", sa.String(length=255), nullable=True),
        sa.Column("city", sa.String(length=120), nullable=True),
        sa.Column("province", sa.String(length=120), nullable=True),
        sa.Column("country", sa.String(length=120), server_default="Angola", nullable=False),
        sa.Column("total_area", sa.Numeric(14, 2), nullable=True),
        sa.Column("status", sa.String(length=30), server_default="planning", nullable=False),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("expected_end_date", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        *timestamp_columns(),
        sa.CheckConstraint(
            "status IN ('planning', 'selling', 'completed', 'cancelled')",
            name="ck_developments_status",
        ),
        sa.CheckConstraint("total_area IS NULL OR total_area >= 0", name="ck_developments_total_area"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code", name="uq_developments_code"),
    )
    op.create_index(op.f("ix_developments_code"), "developments", ["code"], unique=True)
    op.create_index("ix_developments_status", "developments", ["status"], unique=False)

    op.create_table(
        "clients",
        uuid_column(),
        sa.Column("client_number", sa.String(length=50), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("document_type", sa.String(length=50), nullable=True),
        sa.Column("document_number", sa.String(length=100), nullable=True),
        sa.Column("tax_number", sa.String(length=100), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("phone", sa.String(length=50), nullable=True),
        sa.Column("alternate_phone", sa.String(length=50), nullable=True),
        sa.Column("address", sa.String(length=255), nullable=True),
        sa.Column("city", sa.String(length=120), nullable=True),
        sa.Column("province", sa.String(length=120), nullable=True),
        sa.Column("country", sa.String(length=120), server_default="Angola", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        *timestamp_columns(),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("client_number", name="uq_clients_client_number"),
    )
    op.create_index(op.f("ix_clients_client_number"), "clients", ["client_number"], unique=True)
    op.create_index(op.f("ix_clients_document_number"), "clients", ["document_number"], unique=False)
    op.create_index(op.f("ix_clients_email"), "clients", ["email"], unique=False)
    op.create_index(op.f("ix_clients_tax_number"), "clients", ["tax_number"], unique=False)

    op.create_table(
        "lots",
        uuid_column(),
        sa.Column("development_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("lot_number", sa.String(length=50), nullable=False),
        sa.Column("block", sa.String(length=50), nullable=True),
        sa.Column("area", sa.Numeric(14, 2), nullable=False),
        sa.Column("price", sa.Numeric(14, 2), nullable=False),
        sa.Column("status", sa.String(length=30), server_default="available", nullable=False),
        sa.Column("registry_number", sa.String(length=100), nullable=True),
        sa.Column("coordinates", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        *timestamp_columns(),
        sa.CheckConstraint(
            "status IN ('available', 'reserved', 'sold', 'blocked', 'cancelled')",
            name="ck_lots_status",
        ),
        sa.CheckConstraint("area > 0", name="ck_lots_area_positive"),
        sa.CheckConstraint("price >= 0", name="ck_lots_price_non_negative"),
        sa.ForeignKeyConstraint(["development_id"], ["developments.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("development_id", "lot_number", "block", name="uq_lots_development_lot_block"),
    )
    op.create_index("ix_lots_development_id", "lots", ["development_id"], unique=False)
    op.create_index("ix_lots_status", "lots", ["status"], unique=False)

    op.create_table(
        "contracts",
        uuid_column(),
        sa.Column("contract_number", sa.String(length=50), nullable=False),
        sa.Column("client_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("lot_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("seller_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("contract_date", sa.Date(), nullable=False),
        sa.Column("total_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("down_payment", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("installment_count", sa.Integer(), server_default="1", nullable=False),
        sa.Column("status", sa.String(length=30), server_default="draft", nullable=False),
        sa.Column("signed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        *timestamp_columns(),
        sa.CheckConstraint(
            "status IN ('draft', 'active', 'completed', 'cancelled', 'defaulted')",
            name="ck_contracts_status",
        ),
        sa.CheckConstraint("total_amount >= 0", name="ck_contracts_total_amount_non_negative"),
        sa.CheckConstraint("down_payment >= 0", name="ck_contracts_down_payment_non_negative"),
        sa.CheckConstraint("installment_count > 0", name="ck_contracts_installment_count_positive"),
        sa.ForeignKeyConstraint(["client_id"], ["clients.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["lot_id"], ["lots.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["seller_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("contract_number", name="uq_contracts_contract_number"),
    )
    op.create_index(op.f("ix_contracts_contract_number"), "contracts", ["contract_number"], unique=True)
    op.create_index("ix_contracts_client_id", "contracts", ["client_id"], unique=False)
    op.create_index("ix_contracts_lot_id", "contracts", ["lot_id"], unique=False)
    op.create_index("ix_contracts_seller_id", "contracts", ["seller_id"], unique=False)
    op.create_index("ix_contracts_status", "contracts", ["status"], unique=False)

    op.create_table(
        "payments",
        uuid_column(),
        sa.Column("contract_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("payment_number", sa.String(length=50), nullable=False),
        sa.Column("installment_number", sa.Integer(), nullable=True),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("amount_due", sa.Numeric(14, 2), nullable=False),
        sa.Column("amount_paid", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("payment_method", sa.String(length=50), nullable=True),
        sa.Column("bank_reference", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=30), server_default="pending", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        *timestamp_columns(),
        sa.CheckConstraint(
            "status IN ('pending', 'partial', 'paid', 'overdue', 'cancelled', 'refunded')",
            name="ck_payments_status",
        ),
        sa.CheckConstraint("amount_due >= 0", name="ck_payments_amount_due_non_negative"),
        sa.CheckConstraint("amount_paid >= 0", name="ck_payments_amount_paid_non_negative"),
        sa.CheckConstraint(
            "installment_number IS NULL OR installment_number > 0",
            name="ck_payments_installment_number_positive",
        ),
        sa.ForeignKeyConstraint(["contract_id"], ["contracts.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("payment_number", name="uq_payments_payment_number"),
    )
    op.create_index(op.f("ix_payments_payment_number"), "payments", ["payment_number"], unique=True)
    op.create_index("ix_payments_contract_id", "payments", ["contract_id"], unique=False)
    op.create_index("ix_payments_due_date", "payments", ["due_date"], unique=False)
    op.create_index("ix_payments_status", "payments", ["status"], unique=False)

    op.create_table(
        "receipts",
        uuid_column(),
        sa.Column("receipt_number", sa.String(length=50), nullable=False),
        sa.Column("payment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("issued_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("issued_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("status", sa.String(length=30), server_default="issued", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        *timestamp_columns(),
        sa.CheckConstraint(
            "status IN ('issued', 'cancelled')",
            name="ck_receipts_status",
        ),
        sa.CheckConstraint("amount >= 0", name="ck_receipts_amount_non_negative"),
        sa.ForeignKeyConstraint(["issued_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["payment_id"], ["payments.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("receipt_number", name="uq_receipts_receipt_number"),
    )
    op.create_index(op.f("ix_receipts_receipt_number"), "receipts", ["receipt_number"], unique=True)
    op.create_index("ix_receipts_payment_id", "receipts", ["payment_id"], unique=False)
    op.create_index("ix_receipts_issued_by_id", "receipts", ["issued_by_id"], unique=False)

    op.create_table(
        "documents",
        uuid_column(),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("document_type", sa.String(length=80), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("file_path", sa.String(length=500), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=True),
        sa.Column("file_size", sa.Integer(), nullable=True),
        sa.Column("checksum", sa.String(length=128), nullable=True),
        sa.Column("uploaded_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("development_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("client_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("lot_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("contract_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("payment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("receipt_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        *timestamp_columns(),
        sa.CheckConstraint("file_size IS NULL OR file_size >= 0", name="ck_documents_file_size_non_negative"),
        sa.ForeignKeyConstraint(["client_id"], ["clients.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["contract_id"], ["contracts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["development_id"], ["developments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["lot_id"], ["lots.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["payment_id"], ["payments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["receipt_id"], ["receipts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_documents_uploaded_by_id", "documents", ["uploaded_by_id"], unique=False)
    op.create_index("ix_documents_development_id", "documents", ["development_id"], unique=False)
    op.create_index("ix_documents_client_id", "documents", ["client_id"], unique=False)
    op.create_index("ix_documents_lot_id", "documents", ["lot_id"], unique=False)
    op.create_index("ix_documents_contract_id", "documents", ["contract_id"], unique=False)
    op.create_index("ix_documents_payment_id", "documents", ["payment_id"], unique=False)
    op.create_index("ix_documents_receipt_id", "documents", ["receipt_id"], unique=False)
    op.create_index("ix_documents_document_type", "documents", ["document_type"], unique=False)

    op.create_table(
        "audit_logs",
        uuid_column(),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("entity_name", sa.String(length=120), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("user_agent", sa.String(length=500), nullable=True),
        sa.Column("old_values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("new_values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_logs_user_id", "audit_logs", ["user_id"], unique=False)
    op.create_index("ix_audit_logs_entity", "audit_logs", ["entity_name", "entity_id"], unique=False)
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"], unique=False)

    op.create_table(
        "user_permissions",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("permission_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("granted_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        *timestamp_columns(),
        sa.ForeignKeyConstraint(["granted_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["permission_id"], ["permissions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "permission_id"),
    )
    op.create_index("ix_user_permissions_user_id", "user_permissions", ["user_id"], unique=False)
    op.create_index("ix_user_permissions_permission_id", "user_permissions", ["permission_id"], unique=False)
    op.create_index("ix_user_permissions_granted_by_id", "user_permissions", ["granted_by_id"], unique=False)

    op.execute("COMMENT ON TABLE developments IS 'Empreendimentos imobiliarios'")
    op.execute("COMMENT ON TABLE clients IS 'Clientes do ERP imobiliario'")
    op.execute("COMMENT ON TABLE lots IS 'Lotes dos empreendimentos'")
    op.execute("COMMENT ON TABLE contracts IS 'Contratos de venda/reserva de lotes'")
    op.execute("COMMENT ON TABLE payments IS 'Pagamentos vinculados a contratos'")
    op.execute("COMMENT ON TABLE receipts IS 'Recibos emitidos para pagamentos'")
    op.execute("COMMENT ON TABLE permissions IS 'Permissoes do sistema'")
    op.execute("COMMENT ON TABLE user_permissions IS 'Permissoes atribuidas aos utilizadores'")
    op.execute("COMMENT ON TABLE audit_logs IS 'Registos de auditoria do sistema'")
    op.execute("COMMENT ON TABLE documents IS 'Documentos anexados a entidades do ERP'")


def downgrade() -> None:
    op.drop_index("ix_user_permissions_granted_by_id", table_name="user_permissions")
    op.drop_index("ix_user_permissions_permission_id", table_name="user_permissions")
    op.drop_index("ix_user_permissions_user_id", table_name="user_permissions")
    op.drop_table("user_permissions")

    op.drop_index("ix_audit_logs_created_at", table_name="audit_logs")
    op.drop_index("ix_audit_logs_entity", table_name="audit_logs")
    op.drop_index("ix_audit_logs_user_id", table_name="audit_logs")
    op.drop_table("audit_logs")

    op.drop_index("ix_documents_document_type", table_name="documents")
    op.drop_index("ix_documents_receipt_id", table_name="documents")
    op.drop_index("ix_documents_payment_id", table_name="documents")
    op.drop_index("ix_documents_contract_id", table_name="documents")
    op.drop_index("ix_documents_lot_id", table_name="documents")
    op.drop_index("ix_documents_client_id", table_name="documents")
    op.drop_index("ix_documents_development_id", table_name="documents")
    op.drop_index("ix_documents_uploaded_by_id", table_name="documents")
    op.drop_table("documents")

    op.drop_index("ix_receipts_issued_by_id", table_name="receipts")
    op.drop_index("ix_receipts_payment_id", table_name="receipts")
    op.drop_index(op.f("ix_receipts_receipt_number"), table_name="receipts")
    op.drop_table("receipts")

    op.drop_index("ix_payments_status", table_name="payments")
    op.drop_index("ix_payments_due_date", table_name="payments")
    op.drop_index("ix_payments_contract_id", table_name="payments")
    op.drop_index(op.f("ix_payments_payment_number"), table_name="payments")
    op.drop_table("payments")

    op.drop_index("ix_contracts_status", table_name="contracts")
    op.drop_index("ix_contracts_seller_id", table_name="contracts")
    op.drop_index("ix_contracts_lot_id", table_name="contracts")
    op.drop_index("ix_contracts_client_id", table_name="contracts")
    op.drop_index(op.f("ix_contracts_contract_number"), table_name="contracts")
    op.drop_table("contracts")

    op.drop_index("ix_lots_status", table_name="lots")
    op.drop_index("ix_lots_development_id", table_name="lots")
    op.drop_table("lots")

    op.drop_index(op.f("ix_clients_tax_number"), table_name="clients")
    op.drop_index(op.f("ix_clients_email"), table_name="clients")
    op.drop_index(op.f("ix_clients_document_number"), table_name="clients")
    op.drop_index(op.f("ix_clients_client_number"), table_name="clients")
    op.drop_table("clients")

    op.drop_index("ix_developments_status", table_name="developments")
    op.drop_index(op.f("ix_developments_code"), table_name="developments")
    op.drop_table("developments")

    op.drop_index("ix_permissions_module", table_name="permissions")
    op.drop_index(op.f("ix_permissions_code"), table_name="permissions")
    op.drop_table("permissions")
