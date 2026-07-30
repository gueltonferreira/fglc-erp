"""Domain inventory for FGLC → multi-tenant migration preparation (Phase 2.4).

Read-only catalogue of commercial and platform tables and whether they already
carry ``tenant_id``. Does **not** migrate or backfill data.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import StrEnum


class TenantIdStatus(StrEnum):
    PRESENT = "present"  # column exists and is used
    MISSING = "missing"  # needs future backfill (NOT this phase)
    PLATFORM = "platform"  # platform-scoped, not commercial
    N_A = "n_a"  # global identity / not tenant-owned


@dataclass(frozen=True, slots=True)
class TableInventoryEntry:
    table_name: str
    entity_type: str
    tenant_id_status: TenantIdStatus
    notes: str = ""
    backfill_required: bool = False

    def to_dict(self) -> dict:
        d = asdict(self)
        d["tenant_id_status"] = self.tenant_id_status.value
        return d


# Static inventory aligned with docs/zentra/tenant-management/10-fglc-migration.md §2.
# Status reflects current schema — never mutates production data.
DOMAIN_INVENTORY: tuple[TableInventoryEntry, ...] = (
    # Already tenant-scoped
    TableInventoryEntry("users", "user", TenantIdStatus.PRESENT, "FGLC users; link via legacy_identity_links"),
    TableInventoryEntry("company_settings", "company_settings", TenantIdStatus.PRESENT),
    TableInventoryEntry("developments", "development", TenantIdStatus.PRESENT),
    TableInventoryEntry("clients", "client", TenantIdStatus.PRESENT),
    TableInventoryEntry("finance_tasks", "finance_task", TenantIdStatus.PRESENT),
    TableInventoryEntry("notifications", "notification", TenantIdStatus.PRESENT),
    TableInventoryEntry("development_financial_obligations", "development_obligation", TenantIdStatus.PRESENT),
    TableInventoryEntry("settlement_obligations", "settlement", TenantIdStatus.PRESENT),
    # Commercial domain — missing tenant_id (future backfill phases)
    TableInventoryEntry("lots", "lot", TenantIdStatus.MISSING, "via development", backfill_required=True),
    TableInventoryEntry("reservations", "reservation", TenantIdStatus.MISSING, "via lot/development", backfill_required=True),
    TableInventoryEntry("contracts", "contract", TenantIdStatus.MISSING, "via lot/client", backfill_required=True),
    TableInventoryEntry("payments", "payment", TenantIdStatus.MISSING, backfill_required=True),
    TableInventoryEntry("receipts", "receipt", TenantIdStatus.MISSING, backfill_required=True),
    TableInventoryEntry("documents", "document", TenantIdStatus.MISSING, backfill_required=True),
    TableInventoryEntry("leads", "lead", TenantIdStatus.MISSING, backfill_required=True),
    TableInventoryEntry("commercial_contacts", "commercial_contact", TenantIdStatus.MISSING, backfill_required=True),
    TableInventoryEntry("workflow_instances", "workflow_instance", TenantIdStatus.MISSING, backfill_required=True),
    TableInventoryEntry("approval_requests", "approval_request", TenantIdStatus.MISSING, backfill_required=True),
    TableInventoryEntry("audit_logs", "audit_log", TenantIdStatus.MISSING, backfill_required=True),
    # Platform / identity (Phase 2.2–2.3)
    TableInventoryEntry("global_users", "global_user", TenantIdStatus.N_A, "global identity"),
    TableInventoryEntry("tenant_memberships", "tenant_membership", TenantIdStatus.PLATFORM),
    TableInventoryEntry("legacy_identity_links", "legacy_identity_link", TenantIdStatus.PLATFORM),
    TableInventoryEntry("tenant_entity_associations", "tenant_entity_association", TenantIdStatus.PLATFORM, "Phase 2.4 prep"),
)


def list_inventory() -> list[dict]:
    return [e.to_dict() for e in DOMAIN_INVENTORY]


def tables_missing_tenant_id() -> list[TableInventoryEntry]:
    return [e for e in DOMAIN_INVENTORY if e.tenant_id_status == TenantIdStatus.MISSING]


def tables_with_tenant_id() -> list[TableInventoryEntry]:
    return [e for e in DOMAIN_INVENTORY if e.tenant_id_status == TenantIdStatus.PRESENT]


def inventory_summary() -> dict:
    present = tables_with_tenant_id()
    missing = tables_missing_tenant_id()
    return {
        "total_catalogued": len(DOMAIN_INVENTORY),
        "with_tenant_id": len(present),
        "missing_tenant_id": len(missing),
        "backfill_required_count": len([e for e in DOMAIN_INVENTORY if e.backfill_required]),
        "backfill_executed": False,
        "entries": list_inventory(),
    }
