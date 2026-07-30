"""Constants for FGLC tenant activation (Phase 3.1)."""

from __future__ import annotations

MIGRATION_NAME = "fglc_tenant_activation_3_1"
BOOTSTRAP_META_KEY = "fglc_activation_bootstrap"

# Internal plan — no billing; preserves FGLC modules without limits.
FGLC_LEGACY_PLAN_CODE = "fglc_legacy_enterprise"
FGLC_LEGACY_PLAN_NAME = "FGLC Legacy Enterprise"

# Domains used by FGLC today / future Zentra subdomain.
PRIMARY_HOST = "erp.fglc.co.mz"
SECONDARY_HOSTS = ("fglc.local", "fglc.zentra.local")

# Explicit operational inventory (Phase 3.1 scope).
# platform.admin is excluded — platform role, not FGLC tenant membership.
OPERATIONAL_USER_EMAILS: frozenset[str] = frozenset(
    {
        "admin@fglc.com",
        "gerente@fglc.com",
        "comercial@fglc.com",
        "caixa@fglc.com",
        "gueltonferreira@fglc.com",
    }
)

# Legacy Role.code → tenant role code
LEGACY_TO_TENANT_ROLE: dict[str, str] = {
    "administrador": "tenant_administrator",
    "gerente": "manager",
    "comercial": "commercial",
    "caixa": "cashier",
    "diretor": "manager",
    "financeiro": "cashier",
    "juridico": "auditor",
}

# admin@fglc.com is the primary owner
OWNER_EMAIL = "admin@fglc.com"

TENANT_STANDARD_ROLES: tuple[tuple[str, str, str], ...] = (
    ("tenant_owner", "Tenant Owner", "Proprietário do tenant FGLC"),
    ("tenant_administrator", "Tenant Administrator", "Administrador do tenant FGLC"),
    ("manager", "Manager", "Gerente operacional"),
    ("commercial", "Commercial", "Equipa comercial"),
    ("cashier", "Cashier", "Caixa / tesouraria"),
    ("auditor", "Auditor", "Auditoria e consulta"),
)

COMMERCIAL_TABLES_FORBIDDEN = (
    "lots",
    "clients",
    "contracts",
    "reservations",
    "payments",
    "receipts",
    "developments",
    "workflow_instances",
)
