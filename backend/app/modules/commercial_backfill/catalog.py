"""Closed inventory of commercial tables for Phase 3.2 dry-run.

Classification letters (per table, multi-tag allowed):
  A — tenant_id column exists and is filled
  B — tenant_id column exists and is null (unexpected for NOT NULL cols)
  C — tenant_id column does not exist yet
  D — tenant derivable directly (column or single-tenant assumption)
  E — tenant derivable by join
  F — ambiguous (multiple derivation paths may disagree)
  G — may produce orphans (broken FK / missing parent)
  H — out of scope for commercial backfill
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import StrEnum


class TableClass(StrEnum):
    A_FILLED = "A"
    B_NULL = "B"
    C_NO_COLUMN = "C"
    D_DIRECT = "D"
    E_JOIN = "E"
    F_AMBIGUOUS = "F"
    G_ORPHAN_RISK = "G"
    H_OUT_OF_SCOPE = "H"


class DerivationKind(StrEnum):
    DIRECT_COLUMN = "direct_column"
    VIA_DEVELOPMENT = "via_development"
    VIA_LOT_DEVELOPMENT = "via_lot_development"
    VIA_CLIENT = "via_client"
    VIA_CONTRACT_LOT = "via_contract_lot"
    VIA_PAYMENT_CONTRACT = "via_payment_contract"
    VIA_SETTLEMENT = "via_settlement"
    VIA_OBLIGATION = "via_obligation"
    VIA_LEAD = "via_lead"
    VIA_WORKFLOW = "via_workflow"
    VIA_DOCUMENTATION_ITEM = "via_documentation_item"
    VIA_POST_SALE = "via_post_sale"
    VIA_APPROVAL_REQUEST = "via_approval_request"
    VIA_USER = "via_user"
    VIA_DOCUMENT_OWNER = "via_document_owner"
    MULTI_PATH = "multi_path"
    NONE = "none"
    VIRTUAL = "virtual"  # no physical table (e.g. installments)


class ReadinessState(StrEnum):
    READY = "READY"
    BLOCKED = "BLOCKED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"


@dataclass(frozen=True, slots=True)
class CatalogEntry:
    table_name: str
    entity_type: str
    classes: tuple[str, ...]
    derivation: DerivationKind
    execution_order: int | None
    has_tenant_id_column: bool
    notes: str = ""
    conflict_paths: tuple[str, ...] = ()
    parent_tables: tuple[str, ...] = ()
    financial: bool = False
    numbering_columns: tuple[str, ...] = ()
    default_state: ReadinessState = ReadinessState.READY
    analyzer: str = "generic"  # key into analyzer registry

    def to_dict(self) -> dict:
        d = asdict(self)
        d["derivation"] = self.derivation.value
        d["default_state"] = self.default_state.value
        d["classes"] = list(self.classes)
        return d


# Execution order for future apply (Phase 3.3+). Derived from FK DAG.
# Lower = earlier. None = out of scope / virtual.
COMMERCIAL_CATALOG: tuple[CatalogEntry, ...] = (
    # ── Already tenant-aware (verify only) ───────────────────────────────────
    CatalogEntry(
        "developments",
        "development",
        ("A", "D"),
        DerivationKind.DIRECT_COLUMN,
        1,
        True,
        notes="Canonical root; already FGLC-scoped",
        financial=False,
        numbering_columns=("code",),
        analyzer="direct_filled",
    ),
    CatalogEntry(
        "clients",
        "client",
        ("A", "D"),
        DerivationKind.DIRECT_COLUMN,
        3,
        True,
        notes="Already tenant-scoped; nulls unexpected",
        numbering_columns=("client_number",),
        analyzer="direct_filled",
    ),
    CatalogEntry(
        "finance_tasks",
        "finance_task",
        ("A", "D"),
        DerivationKind.DIRECT_COLUMN,
        14,
        True,
        notes="Already tenant-scoped",
        analyzer="direct_filled",
    ),
    CatalogEntry(
        "notifications",
        "notification",
        ("A", "D"),
        DerivationKind.DIRECT_COLUMN,
        15,
        True,
        notes="Already tenant-scoped",
        analyzer="direct_filled",
    ),
    CatalogEntry(
        "development_financial_obligations",
        "development_obligation",
        ("A", "D"),
        DerivationKind.DIRECT_COLUMN,
        12,
        True,
        notes="Already tenant-scoped",
        financial=True,
        analyzer="direct_filled",
    ),
    CatalogEntry(
        "settlement_obligations",
        "settlement",
        ("A", "D", "F"),
        DerivationKind.MULTI_PATH,
        11,
        True,
        notes="Already tenant-scoped; validate vs development/client/contract joins",
        conflict_paths=("direct", "via_development", "via_client", "via_contract_lot"),
        parent_tables=("developments", "clients", "contracts", "lots"),
        financial=True,
        analyzer="settlement_verify",
    ),
    # ── Missing tenant_id — join-derived ─────────────────────────────────────
    CatalogEntry(
        "lots",
        "lot",
        ("B", "E", "G"),
        DerivationKind.VIA_DEVELOPMENT,
        2,
        True,
        notes="tenant = developments.tenant_id",
        parent_tables=("developments",),
        analyzer="lots",
    ),
    CatalogEntry(
        "leads",
        "lead",
        ("B", "E", "F", "G"),
        DerivationKind.MULTI_PATH,
        4,
        True,
        notes="Prefer development; fallback client; conflict if both disagree",
        conflict_paths=("via_development", "via_client"),
        parent_tables=("developments", "clients"),
        analyzer="leads",
    ),
    CatalogEntry(
        "workflow_instances",
        "deal",
        ("B", "E", "F", "G"),
        DerivationKind.MULTI_PATH,
        5,
        True,
        notes="Deals = workflow_instances; prefer development → lot → client",
        conflict_paths=("via_development", "via_lot_development", "via_client"),
        parent_tables=("developments", "lots", "clients"),
        analyzer="workflow_instances",
    ),
    CatalogEntry(
        "reservations",
        "reservation",
        ("B", "E", "F", "G"),
        DerivationKind.MULTI_PATH,
        6,
        True,
        notes="Prefer lot→development; conflict if client.tenant_id differs",
        conflict_paths=("via_lot_development", "via_client"),
        parent_tables=("lots", "clients", "developments"),
        numbering_columns=("reservation_number",),
        analyzer="reservations",
    ),
    CatalogEntry(
        "contracts",
        "contract",
        ("B", "E", "F", "G"),
        DerivationKind.MULTI_PATH,
        7,
        True,
        notes="Prefer lot→development; conflict if client.tenant_id differs",
        conflict_paths=("via_lot_development", "via_client"),
        parent_tables=("lots", "clients", "developments"),
        financial=True,
        numbering_columns=("contract_number",),
        analyzer="contracts",
    ),
    CatalogEntry(
        "payments",
        "payment",
        ("B", "E", "G"),
        DerivationKind.VIA_CONTRACT_LOT,
        8,
        True,
        notes="Installment schedule lives here (installment_number); no installments table",
        parent_tables=("contracts", "lots", "developments"),
        financial=True,
        numbering_columns=("payment_number", "installment_number"),
        analyzer="payments",
    ),
    CatalogEntry(
        "receipts",
        "receipt",
        ("B", "E", "G"),
        DerivationKind.VIA_PAYMENT_CONTRACT,
        9,
        True,
        parent_tables=("payments", "contracts", "lots", "developments"),
        financial=True,
        numbering_columns=("receipt_number",),
        analyzer="receipts",
    ),
    CatalogEntry(
        "documents",
        "document",
        ("B", "E", "F", "G"),
        DerivationKind.VIA_DOCUMENT_OWNER,
        12,
        True,
        notes="Single owner FK; derive tenant from owner chain",
        parent_tables=("developments", "clients", "lots", "contracts", "payments", "receipts"),
        analyzer="documents",
    ),
    CatalogEntry(
        "commercial_contacts",
        "commercial_contact",
        ("B", "E", "G"),
        DerivationKind.VIA_LEAD,
        5,
        True,
        parent_tables=("leads",),
        analyzer="via_lead",
    ),
    CatalogEntry(
        "commercial_follow_ups",
        "commercial_follow_up",
        ("B", "E", "G"),
        DerivationKind.VIA_LEAD,
        5,
        True,
        parent_tables=("leads",),
        analyzer="via_lead",
    ),
    CatalogEntry(
        "commercial_agenda_events",
        "visit",
        ("B", "E", "G"),
        DerivationKind.VIA_LEAD,
        5,
        True,
        notes="Visits / agenda",
        parent_tables=("leads",),
        analyzer="via_lead",
    ),
    CatalogEntry(
        "commercial_reminders",
        "commercial_reminder",
        ("B", "E", "G"),
        DerivationKind.VIA_LEAD,
        5,
        True,
        parent_tables=("leads",),
        analyzer="via_lead",
    ),
    CatalogEntry(
        "development_maps",
        "development_map",
        ("B", "E", "G"),
        DerivationKind.VIA_DEVELOPMENT,
        2,
        True,
        parent_tables=("developments",),
        analyzer="via_development_fk",
    ),
    CatalogEntry(
        "receivables",
        "receivable",
        ("B", "E", "F", "G"),
        DerivationKind.MULTI_PATH,
        10,
        True,
        conflict_paths=("via_contract_lot", "via_client", "via_lot_development"),
        parent_tables=("contracts", "clients", "lots"),
        financial=True,
        analyzer="receivables",
    ),
    CatalogEntry(
        "financial_events",
        "financial_event",
        ("B", "E", "G"),
        DerivationKind.VIA_CONTRACT_LOT,
        10,
        True,
        parent_tables=("contracts", "payments", "receipts"),
        financial=True,
        analyzer="financial_events",
    ),
    CatalogEntry(
        "payment_allocations",
        "payment_allocation",
        ("B", "E", "G"),
        DerivationKind.VIA_PAYMENT_CONTRACT,
        10,
        True,
        parent_tables=("receipts", "payments"),
        financial=True,
        analyzer="payment_allocations",
    ),
    CatalogEntry(
        "cash_sessions",
        "cash_session",
        ("B", "E", "G"),
        DerivationKind.VIA_USER,
        13,
        True,
        notes="Derive via opened_by users.tenant_id",
        parent_tables=("users",),
        analyzer="cash_sessions",
        default_state=ReadinessState.REVIEW_REQUIRED,
    ),
    CatalogEntry(
        "settlement_payments",
        "settlement_payment",
        ("B", "E", "G"),
        DerivationKind.VIA_SETTLEMENT,
        11,
        True,
        parent_tables=("settlement_obligations",),
        financial=True,
        analyzer="via_settlement",
    ),
    CatalogEntry(
        "settlement_payment_attachments",
        "settlement_payment_attachment",
        ("B", "E", "G"),
        DerivationKind.VIA_SETTLEMENT,
        12,
        True,
        parent_tables=("settlement_payments", "settlement_obligations"),
        analyzer="settlement_payment_attachments",
    ),
    CatalogEntry(
        "development_obligation_payments",
        "development_obligation_payment",
        ("B", "E", "G"),
        DerivationKind.VIA_OBLIGATION,
        12,
        True,
        parent_tables=("development_financial_obligations",),
        financial=True,
        analyzer="via_obligation",
    ),
    CatalogEntry(
        "development_obligation_payment_attachments",
        "development_obligation_payment_attachment",
        ("B", "E", "G"),
        DerivationKind.VIA_OBLIGATION,
        13,
        True,
        parent_tables=("development_obligation_payments",),
        analyzer="obligation_payment_attachments",
    ),
    CatalogEntry(
        "development_obligation_lot_events",
        "development_obligation_lot_event",
        ("B", "E", "G"),
        DerivationKind.VIA_OBLIGATION,
        12,
        True,
        parent_tables=("development_financial_obligations", "lots"),
        analyzer="via_obligation",
    ),
    CatalogEntry(
        "post_sale_services",
        "post_sale_service",
        ("B", "E", "F", "G"),
        DerivationKind.MULTI_PATH,
        12,
        True,
        conflict_paths=("via_client", "via_lot_development"),
        parent_tables=("clients", "lots"),
        analyzer="post_sale_services",
    ),
    CatalogEntry(
        "post_sale_charges",
        "post_sale_charge",
        ("B", "E", "G"),
        DerivationKind.VIA_POST_SALE,
        13,
        True,
        parent_tables=("post_sale_services",),
        financial=True,
        analyzer="post_sale_charges",
    ),
    CatalogEntry(
        "post_sale_receipts",
        "post_sale_receipt",
        ("B", "E", "G"),
        DerivationKind.VIA_POST_SALE,
        13,
        True,
        parent_tables=("post_sale_charges", "post_sale_services"),
        financial=True,
        analyzer="post_sale_receipts",
    ),
    CatalogEntry(
        "sale_documentation_items",
        "sale_documentation_item",
        ("B", "E", "G"),
        DerivationKind.VIA_WORKFLOW,
        12,
        True,
        parent_tables=("workflow_instances", "contracts"),
        analyzer="sale_documentation_items",
    ),
    CatalogEntry(
        "sale_documentation_attachments",
        "sale_documentation_attachment",
        ("B", "E", "G"),
        DerivationKind.VIA_DOCUMENTATION_ITEM,
        13,
        True,
        parent_tables=("sale_documentation_items",),
        analyzer="sale_documentation_attachments",
    ),
    CatalogEntry(
        "sale_documentation_events",
        "sale_documentation_event",
        ("B", "E", "G"),
        DerivationKind.VIA_DOCUMENTATION_ITEM,
        13,
        True,
        parent_tables=("sale_documentation_items",),
        analyzer="sale_documentation_events",
    ),
    CatalogEntry(
        "workflow_transitions",
        "workflow_transition",
        ("B", "E", "G"),
        DerivationKind.VIA_WORKFLOW,
        14,
        True,
        parent_tables=("workflow_instances",),
        analyzer="workflow_transitions",
    ),
    CatalogEntry(
        "workflow_transition_documents",
        "workflow_transition_document",
        ("B", "E", "G"),
        DerivationKind.VIA_WORKFLOW,
        14,
        True,
        parent_tables=("workflow_transitions", "documents"),
        analyzer="workflow_transition_documents",
    ),
    CatalogEntry(
        "workflow_event_log",
        "workflow_event",
        ("B", "E", "G"),
        DerivationKind.VIA_WORKFLOW,
        14,
        True,
        notes="Via aggregate_id → workflow_instances when aggregate_type=workflow_instance",
        parent_tables=("workflow_instances",),
        analyzer="workflow_event_log",
        default_state=ReadinessState.REVIEW_REQUIRED,
    ),
    CatalogEntry(
        "approval_requests",
        "approval_request",
        ("B", "E", "F", "G"),
        DerivationKind.VIA_USER,
        14,
        True,
        notes="Primary via requested_by user; subject may imply commercial entity",
        parent_tables=("users",),
        numbering_columns=("reference_number",),
        analyzer="approval_requests",
        default_state=ReadinessState.REVIEW_REQUIRED,
    ),
    CatalogEntry(
        "approval_request_steps",
        "approval_request_step",
        ("B", "E", "G"),
        DerivationKind.VIA_APPROVAL_REQUEST,
        15,
        True,
        parent_tables=("approval_requests",),
        analyzer="via_approval_request",
        default_state=ReadinessState.REVIEW_REQUIRED,
    ),
    CatalogEntry(
        "approval_decisions",
        "approval_decision",
        ("B", "E", "G"),
        DerivationKind.VIA_APPROVAL_REQUEST,
        15,
        True,
        parent_tables=("approval_requests",),
        analyzer="via_approval_request",
        default_state=ReadinessState.REVIEW_REQUIRED,
    ),
    CatalogEntry(
        "approval_executions",
        "approval_execution",
        ("B", "E", "G"),
        DerivationKind.VIA_APPROVAL_REQUEST,
        15,
        True,
        parent_tables=("approval_requests",),
        analyzer="via_approval_request",
        default_state=ReadinessState.REVIEW_REQUIRED,
    ),
    CatalogEntry(
        "audit_logs",
        "audit_log",
        ("B", "E", "G"),
        DerivationKind.VIA_USER,
        16,
        True,
        notes="Commercial audit via user.tenant_id; null user = orphan/review",
        parent_tables=("users",),
        analyzer="audit_logs",
        default_state=ReadinessState.REVIEW_REQUIRED,
    ),
    # ── Virtual / out of scope ───────────────────────────────────────────────
    CatalogEntry(
        "installments",
        "installment",
        ("H",),
        DerivationKind.VIRTUAL,
        None,
        False,
        notes="No installments table — schedule is payments.installment_number",
        default_state=ReadinessState.OUT_OF_SCOPE,
        analyzer="virtual",
    ),
    CatalogEntry(
        "deals",
        "deal_alias",
        ("H",),
        DerivationKind.VIRTUAL,
        None,
        False,
        notes="Alias of workflow_instances (analysed separately)",
        default_state=ReadinessState.OUT_OF_SCOPE,
        analyzer="virtual",
    ),
    CatalogEntry(
        "attachments",
        "attachment_alias",
        ("H",),
        DerivationKind.VIRTUAL,
        None,
        False,
        notes="Covered by settlement_*/development_obligation_*/sale_documentation_*_attachments",
        default_state=ReadinessState.OUT_OF_SCOPE,
        analyzer="virtual",
    ),
    CatalogEntry(
        "users",
        "user",
        ("A", "H"),
        DerivationKind.DIRECT_COLUMN,
        None,
        True,
        notes="Identity — not commercial backfill (Phase 3.1)",
        default_state=ReadinessState.OUT_OF_SCOPE,
        analyzer="out_of_scope",
    ),
    CatalogEntry(
        "company_settings",
        "company_settings",
        ("A", "H"),
        DerivationKind.DIRECT_COLUMN,
        None,
        True,
        notes="Branding/settings — not commercial backfill",
        default_state=ReadinessState.OUT_OF_SCOPE,
        analyzer="out_of_scope",
    ),
    CatalogEntry(
        "approval_policies",
        "approval_policy",
        ("H",),
        DerivationKind.NONE,
        None,
        False,
        notes="Global policy catalog — not tenant-commercial data",
        default_state=ReadinessState.OUT_OF_SCOPE,
        analyzer="out_of_scope",
    ),
    CatalogEntry(
        "approval_operations",
        "approval_operation",
        ("H",),
        DerivationKind.NONE,
        None,
        False,
        default_state=ReadinessState.OUT_OF_SCOPE,
        analyzer="out_of_scope",
    ),
    CatalogEntry(
        "approval_escalation_paths",
        "approval_escalation_path",
        ("H",),
        DerivationKind.NONE,
        None,
        False,
        default_state=ReadinessState.OUT_OF_SCOPE,
        analyzer="out_of_scope",
    ),
    CatalogEntry(
        "approval_escalation_levels",
        "approval_escalation_level",
        ("H",),
        DerivationKind.NONE,
        None,
        False,
        default_state=ReadinessState.OUT_OF_SCOPE,
        analyzer="out_of_scope",
    ),
    CatalogEntry(
        "approval_policy_steps",
        "approval_policy_step",
        ("H",),
        DerivationKind.NONE,
        None,
        False,
        default_state=ReadinessState.OUT_OF_SCOPE,
        analyzer="out_of_scope",
    ),
    CatalogEntry(
        "approval_delegations",
        "approval_delegation",
        ("H",),
        DerivationKind.NONE,
        None,
        False,
        notes="User-to-user; defer with identity",
        default_state=ReadinessState.OUT_OF_SCOPE,
        analyzer="out_of_scope",
    ),
    CatalogEntry(
        "payment_plan_templates",
        "payment_plan_template",
        ("H",),
        DerivationKind.NONE,
        None,
        False,
        notes="Global templates — review in later phase if tenantized",
        default_state=ReadinessState.OUT_OF_SCOPE,
        analyzer="out_of_scope",
    ),
)


def catalog_by_table() -> dict[str, CatalogEntry]:
    return {e.table_name: e for e in COMMERCIAL_CATALOG}


def backfill_targets() -> list[CatalogEntry]:
    return [
        e
        for e in COMMERCIAL_CATALOG
        if e.default_state != ReadinessState.OUT_OF_SCOPE and e.analyzer != "virtual"
    ]


def future_execution_order() -> list[dict]:
    targets = [e for e in COMMERCIAL_CATALOG if e.execution_order is not None]
    targets.sort(key=lambda e: (e.execution_order or 999, e.table_name))
    return [
        {
            "order": e.execution_order,
            "table": e.table_name,
            "derivation": e.derivation.value,
            "has_tenant_id_column": e.has_tenant_id_column,
            "parent_tables": list(e.parent_tables),
        }
        for e in targets
    ]


def inventory_summary() -> dict:
    by_class: dict[str, int] = {}
    for e in COMMERCIAL_CATALOG:
        for c in e.classes:
            by_class[c] = by_class.get(c, 0) + 1
    return {
        "total_catalogued": len(COMMERCIAL_CATALOG),
        "backfill_targets": len(backfill_targets()),
        "out_of_scope": len(
            [e for e in COMMERCIAL_CATALOG if e.default_state == ReadinessState.OUT_OF_SCOPE]
        ),
        "with_tenant_id_column": len([e for e in COMMERCIAL_CATALOG if e.has_tenant_id_column]),
        "missing_tenant_id_column": len(
            [
                e
                for e in COMMERCIAL_CATALOG
                if not e.has_tenant_id_column and e.analyzer not in {"virtual", "out_of_scope"}
            ]
        ),
        "class_counts": by_class,
        "entries": [e.to_dict() for e in COMMERCIAL_CATALOG],
        "future_execution_order": future_execution_order(),
    }
