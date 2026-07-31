"""Commercial backfill dry-run service (Phase 3.2).

SELECT-only. Never writes tenant_id. Apply permanently blocked.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import time
import uuid
from typing import Any
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import tenant_flags
from app.modules.commercial_backfill import constants as C
from app.modules.commercial_backfill import report_cache
from app.modules.commercial_backfill.analyzers import analyze_entry
from app.modules.commercial_backfill.catalog import (
    COMMERCIAL_CATALOG,
    ReadinessState,
    catalog_by_table,
    future_execution_order,
    inventory_summary,
)
from app.modules.commercial_backfill.checksums import integrity_report
from app.models.tenant import FGLC_TENANT_ID, FGLC_TENANT_SLUG, Tenant


class CommercialBackfillService:
    """Idempotent dry-run engine for FGLC commercial tenant_id projection."""

    @classmethod
    async def resolve_fglc_tenant(cls, db: AsyncSession) -> dict[str, Any]:
        result = await db.execute(select(Tenant).where(Tenant.id == FGLC_TENANT_ID))
        tenant = result.scalar_one_or_none()
        if tenant is None:
            result = await db.execute(select(Tenant).where(Tenant.slug == FGLC_TENANT_SLUG))
            tenant = result.scalar_one_or_none()
        if tenant is None:
            return {"ok": False, "tenant_id": None, "slug": None, "error": "FGLC tenant missing"}
        return {
            "ok": True,
            "tenant_id": str(tenant.id),
            "slug": tenant.slug,
            "canonical_match": tenant.id == FGLC_TENANT_ID and tenant.slug == FGLC_TENANT_SLUG,
        }

    @classmethod
    async def _row_counts_guard(cls, db: AsyncSession, tables: list[str]) -> dict[str, int]:
        """Capture counts before/after to prove zero persistence."""
        out: dict[str, int] = {}
        for table in tables:
            try:
                n = (await db.execute(text(f"SELECT COUNT(*) FROM {table}"))).scalar_one()
                out[table] = int(n)
            except Exception:
                await db.rollback()
                out[table] = -1
        return out

    @classmethod
    async def dry_run(
        cls,
        db: AsyncSession,
        *,
        correlation_id: str | None = None,
        idempotency_key: str | None = None,
        table_filter: str | None = None,
        tenant_id: UUID | None = None,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        corr = correlation_id or str(uuid.uuid4())
        tid = tenant_id or FGLC_TENANT_ID
        batch = tenant_flags.commercial_backfill_batch_size()
        strict = tenant_flags.commercial_backfill_strict_validation()

        nested = await db.begin_nested()  # savepoint — rolled back at end
        try:
            fglc = await cls.resolve_fglc_tenant(db)
            if not fglc["ok"]:
                report = {
                    "ok": False,
                    "mode": "dry_run",
                    "persisted": False,
                    "backfill_executed": False,
                    "apply_blocked": True,
                    "correlation_id": corr,
                    "phase": C.PHASE,
                    "decision": "NO-GO",
                    "error": fglc.get("error"),
                }
                report_cache.store_report(report)
                return report

            guard_tables = [
                "lots",
                "contracts",
                "payments",
                "receipts",
                "clients",
                "developments",
                "users",
            ]
            counts_before = await cls._row_counts_guard(db, guard_tables)

            entries = list(COMMERCIAL_CATALOG)
            if table_filter:
                entries = [e for e in entries if e.table_name == table_filter]
                if not entries:
                    return {
                        "ok": False,
                        "error": f"Unknown table: {table_filter}",
                        "persisted": False,
                        "correlation_id": corr,
                    }

            table_reports: list[dict] = []
            for entry in entries:
                analysis = await analyze_entry(db, entry, tid)
                # Enrich with catalog metadata
                payload = analysis.to_dict()
                payload["classes"] = list(entry.classes)
                payload["execution_order"] = entry.execution_order
                payload["has_tenant_id_column"] = entry.has_tenant_id_column
                payload["parent_tables"] = list(entry.parent_tables)
                payload["conflict_paths"] = list(entry.conflict_paths)
                payload["financial"] = entry.financial
                payload["numbering_columns"] = list(entry.numbering_columns)
                table_reports.append(payload)

            integrity = await integrity_report(db, tenant_id=tid)
            counts_after = await cls._row_counts_guard(db, guard_tables)
            unchanged = counts_before == counts_after

            # Prove no tenant_id writes on tables that have the column among targets
            tid_null_probe = await db.execute(
                text(
                    """
                    SELECT
                      (SELECT COUNT(*) FROM developments WHERE tenant_id IS NULL) AS dev_null,
                      (SELECT COUNT(*) FROM clients WHERE tenant_id IS NULL) AS client_null,
                      (SELECT COUNT(*) FROM settlement_obligations WHERE tenant_id IS NULL) AS sett_null
                    """
                )
            )
            probe = dict(tid_null_probe.one()._mapping)

            summary = cls._summarize(table_reports, strict=strict)
            decision = cls._decision(summary, unchanged=unchanged, fglc=fglc, integrity=integrity)

            elapsed_ms = int((time.perf_counter() - started) * 1000)
            to_update = summary["total_to_fill"]
            est_batches = max(1, (to_update + batch - 1) // batch) if to_update else 0
            # Rough estimate: ~5ms/row join-heavy; conservative
            est_duration_s = round((to_update * 0.005) + (est_batches * 0.05), 2)
            est_tx_rows = min(batch, to_update) if to_update else 0

            global_payload = {
                "tables": [
                    {
                        "t": t["table_name"],
                        "n": t["total_records"],
                        "f": t["fglc_proposed"],
                        "o": t["orphans"],
                        "c": t["conflicts"],
                        "a": t["ambiguities"],
                        "cs": t["checksum_before"],
                    }
                    for t in table_reports
                    if t["state"] != ReadinessState.OUT_OF_SCOPE.value
                ],
                "integrity": integrity["checksum_before"],
                "tenant": str(tid),
            }
            global_checksum = hashlib.sha256(
                json.dumps(global_payload, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()

            report: dict[str, Any] = {
                "ok": decision == "GO" or decision == "GO_WITH_REVIEW",
                "mode": "dry_run",
                "persisted": False,
                "backfill_executed": False,
                "apply_blocked": True,
                "phase": C.PHASE,
                "migration_name": C.MIGRATION_NAME,
                "correlation_id": corr,
                "idempotency_key": idempotency_key,
                "tenant": fglc,
                "tenant_enforcement": tenant_flags.enforcement_mode(),
                "flags": {
                    "COMMERCIAL_BACKFILL_ENABLED": tenant_flags.commercial_backfill_enabled(),
                    "COMMERCIAL_BACKFILL_MODE": tenant_flags.commercial_backfill_mode(),
                    "COMMERCIAL_BACKFILL_ALLOW_APPLY": tenant_flags.commercial_backfill_allow_apply(),
                    "COMMERCIAL_BACKFILL_STRICT_VALIDATION": strict,
                    "COMMERCIAL_BACKFILL_BATCH_SIZE": batch,
                },
                "inventory": inventory_summary(),
                "tables": table_reports,
                "summary": summary,
                "integrity": integrity,
                "global_checksum": global_checksum,
                "persistence_guard": {
                    "counts_before": counts_before,
                    "counts_after": counts_after,
                    "unchanged": unchanged,
                    "tenant_id_null_probe": {k: int(v) for k, v in probe.items()},
                },
                "future_execution_order": future_execution_order(),
                "estimates": {
                    "batch_size": batch,
                    "batches": est_batches,
                    "estimated_duration_seconds": est_duration_s,
                    "estimated_transaction_rows": est_tx_rows,
                    "lock_risk": "medium" if to_update > 5000 else "low",
                    "notes": (
                        "Future apply fills nullable tenant_id in batches ordered by "
                        "future_execution_order; schema prep is alembic 043 (nullable only)."
                    ),
                },
                "decision": decision,
                "blockers": summary["critical_blockers"],
                "elapsed_ms": elapsed_ms,
                "generated_at": datetime.datetime.now(datetime.UTC).isoformat(),
            }
            report_cache.store_report(report)
            return report
        finally:
            await nested.rollback()

    @classmethod
    def _summarize(cls, tables: list[dict], *, strict: bool) -> dict:
        in_scope = [t for t in tables if t["state"] != ReadinessState.OUT_OF_SCOPE.value]
        total_conflicts = sum(t["conflicts"] for t in in_scope)
        total_orphans = sum(t["orphans"] for t in in_scope)
        total_amb = sum(t["ambiguities"] for t in in_scope)
        blockers = []
        for t in in_scope:
            if t["state"] == ReadinessState.BLOCKED.value:
                blockers.append(
                    {
                        "table": t["table_name"],
                        "conflicts": t["conflicts"],
                        "orphans": t["orphans"],
                        "other_tenant_proposed": t["other_tenant_proposed"],
                    }
                )
            elif strict and t["orphans"] > 0:
                blockers.append(
                    {
                        "table": t["table_name"],
                        "reason": "orphans_under_strict_validation",
                        "orphans": t["orphans"],
                    }
                )
        # Deduplicate by table
        seen: set[str] = set()
        critical = []
        for b in blockers:
            if b["table"] not in seen:
                seen.add(b["table"])
                critical.append(b)

        # Projected fills from analyzers (nullable columns may already exist; values still null).
        total_to_fill = sum(int(t.get("to_fill") or 0) for t in in_scope)
        return {
            "total_tables": len(tables),
            "in_scope_tables": len(in_scope),
            "total_records": sum(t["total_records"] for t in in_scope),
            "total_to_fill": total_to_fill,
            "total_fglc_proposed": sum(t["fglc_proposed"] for t in in_scope),
            "total_conflicts": total_conflicts,
            "total_orphans": total_orphans,
            "total_ambiguities": total_amb,
            "ready": len([t for t in in_scope if t["state"] == ReadinessState.READY.value]),
            "blocked": len([t for t in in_scope if t["state"] == ReadinessState.BLOCKED.value]),
            "review_required": len(
                [t for t in in_scope if t["state"] == ReadinessState.REVIEW_REQUIRED.value]
            ),
            "out_of_scope": len(
                [t for t in tables if t["state"] == ReadinessState.OUT_OF_SCOPE.value]
            ),
            "critical_blockers": critical,
        }

    @classmethod
    def _decision(
        cls,
        summary: dict,
        *,
        unchanged: bool,
        fglc: dict,
        integrity: dict,
    ) -> str:
        if not unchanged:
            return "NO-GO"
        if not fglc.get("canonical_match"):
            return "NO-GO"
        if not integrity.get("checksums_match"):
            return "NO-GO"
        if summary["total_conflicts"] > 0:
            return "NO-GO"
        if summary["blocked"] > 0:
            return "NO-GO"
        if summary["total_orphans"] > 0:
            return "NO-GO"
        if summary["review_required"] > 0:
            return "GO_WITH_REVIEW"
        return "GO"

    @classmethod
    async def validate(cls, db: AsyncSession, *, correlation_id: str | None = None) -> dict:
        report = await cls.dry_run(db, correlation_id=correlation_id)
        return {
            "ok": report.get("decision") in {"GO", "GO_WITH_REVIEW"},
            "decision": report.get("decision"),
            "persisted": False,
            "backfill_executed": False,
            "apply_blocked": True,
            "correlation_id": report.get("correlation_id"),
            "summary": report.get("summary"),
            "integrity": report.get("integrity"),
            "global_checksum": report.get("global_checksum"),
            "blockers": report.get("blockers"),
            "tenant_enforcement": report.get("tenant_enforcement"),
            "persistence_guard": report.get("persistence_guard"),
        }

    @classmethod
    def latest_report(cls) -> dict:
        report = report_cache.latest_report()
        if report is None:
            return {
                "ok": False,
                "error": "No dry-run report in this process yet. POST dry-run first.",
                "persisted": False,
                "apply_blocked": True,
            }
        return report

    @classmethod
    def table_report(cls, table_name: str) -> dict:
        report = report_cache.latest_report()
        if report is None:
            return {"ok": False, "error": "No report available", "persisted": False}
        for t in report.get("tables", []):
            if t["table_name"] == table_name:
                return {"ok": True, "table": t, "correlation_id": report.get("correlation_id")}
        meta = catalog_by_table().get(table_name)
        if meta:
            return {
                "ok": False,
                "error": f"Table {table_name} catalogued but not in latest report",
                "catalog": meta.to_dict(),
            }
        return {"ok": False, "error": f"Unknown table {table_name}"}

    @classmethod
    def diff(cls) -> dict:
        return report_cache.diff_reports(
            report_cache.previous_report(),
            report_cache.latest_report(),
        )

    @classmethod
    def apply_blocked_response(cls) -> dict:
        return {
            "ok": False,
            "persisted": False,
            "backfill_executed": False,
            "apply_blocked": True,
            "phase": C.PHASE,
            "detail": C.APPLY_BLOCKED_DETAIL,
            "decision": "NO-GO",
        }
