"""Dry-run checksum / inventory reports for migration preparation (Phase 2.4).

Computes read-only counts for tables that already have tenant_id. Never writes
commercial data. May record a TenantMigrationStatus row with status=succeeded
for audit of the dry-run itself.
"""

from __future__ import annotations

import datetime
import hashlib
import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import FGLC_TENANT_ID
from app.models.tenant_management_enums import MigrationStatus
from app.models.tenant_migration_status import TenantMigrationStatus
from app.modules.tenant_management.migration_prep.inventory import (
    DOMAIN_INVENTORY,
    TenantIdStatus,
    inventory_summary,
)


DRY_RUN_MIGRATION_NAME = "fglc_tenant_inventory_dry_run"


class MigrationChecksumService:
    """Read-only inventory checksums for a tenant (default: FGLC)."""

    @classmethod
    async def collect_counts(
        cls,
        db: AsyncSession,
        *,
        tenant_id: UUID = FGLC_TENANT_ID,
    ) -> dict[str, int | None]:
        """Count rows per present-tenant_id table. Missing tables return None."""
        counts: dict[str, int | None] = {}
        for entry in DOMAIN_INVENTORY:
            if entry.tenant_id_status != TenantIdStatus.PRESENT:
                counts[entry.table_name] = None
                continue
            # Safe identifier — only from our static catalogue
            table = entry.table_name
            result = await db.execute(
                text(
                    f"SELECT COUNT(*) FROM {table} WHERE tenant_id = :tid"  # noqa: S608 — static catalogue only
                ),
                {"tid": tenant_id},
            )
            counts[table] = int(result.scalar_one())
        return counts

    @classmethod
    def checksum_payload(cls, counts: dict[str, int | None], *, tenant_id: UUID) -> str:
        payload = json.dumps(
            {"tenant_id": str(tenant_id), "counts": counts},
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(payload.encode()).hexdigest()

    @classmethod
    async def dry_run_report(
        cls,
        db: AsyncSession,
        *,
        tenant_id: UUID = FGLC_TENANT_ID,
        persist_status: bool = False,
    ) -> dict:
        """Build a dry-run report. Optionally record TenantMigrationStatus (no commercial writes)."""
        summary = inventory_summary()
        counts = await cls.collect_counts(db, tenant_id=tenant_id)
        checksum = cls.checksum_payload(counts, tenant_id=tenant_id)

        report = {
            "dry_run": True,
            "backfill_executed": False,
            "tenant_id": str(tenant_id),
            "inventory": summary,
            "counts": counts,
            "checksum": checksum,
            "generated_at": datetime.datetime.now(datetime.UTC).isoformat(),
        }

        if persist_status:
            status_row = TenantMigrationStatus(
                tenant_id=tenant_id,
                migration_name=DRY_RUN_MIGRATION_NAME,
                version="2.4",
                status=MigrationStatus.SUCCEEDED,
                started_at=datetime.datetime.now(datetime.UTC),
                completed_at=datetime.datetime.now(datetime.UTC),
                checksum=checksum,
            )
            db.add(status_row)
            await db.flush()
            report["migration_status_id"] = str(status_row.id)

        return report
