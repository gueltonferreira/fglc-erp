"""Migration preparation package (Phase 2.4) — dry-run only."""

from app.modules.tenant_management.migration_prep.inventory import (
    DOMAIN_INVENTORY,
    inventory_summary,
    list_inventory,
    tables_missing_tenant_id,
    tables_with_tenant_id,
)
from app.modules.tenant_management.migration_prep.checksum import MigrationChecksumService
from app.modules.tenant_management.migration_prep.association_service import AssociationPrepService

__all__ = [
    "DOMAIN_INVENTORY",
    "inventory_summary",
    "list_inventory",
    "tables_missing_tenant_id",
    "tables_with_tenant_id",
    "MigrationChecksumService",
    "AssociationPrepService",
]
