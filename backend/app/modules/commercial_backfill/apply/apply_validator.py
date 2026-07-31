"""Apply validator — readiness gates before any future write."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import tenant_flags
from app.models.tenant import FGLC_TENANT_ID
from app.modules.commercial_backfill.apply.audit_logger import AuditLogger
from app.modules.commercial_backfill.apply.constants import (
    DUAL_CONFIRM_PHRASE,
    DUAL_CONFIRM_PHRASE_2,
    ORPHANS_AUTO_BASELINE,
    ORPHANS_EXCLUDE_BASELINE,
    ROWS_TO_FILL_BASELINE,
)
from app.modules.commercial_backfill.apply.readiness import assert_planning_allowed, readiness_context
from app.modules.commercial_backfill.checksums import integrity_report
from app.modules.commercial_backfill.services.backfill_service import CommercialBackfillService
from app.modules.commercial_backfill.services.orphan_service import OrphanResolutionService


class ApplyValidator:
    """Validates that the environment is ready for a *future* Phase 3.4 apply."""

    @classmethod
    async def validate(
        cls,
        db: AsyncSession,
        *,
        confirm_phrase: str | None = None,
        confirm_phrase_2: str | None = None,
        correlation_id: str | None = None,
        tenant_id: UUID | None = None,
    ) -> dict[str, Any]:
        assert_planning_allowed(operation="apply.validate")
        tid = tenant_id or FGLC_TENANT_ID
        ctx = readiness_context()
        checks: list[dict[str, Any]] = []

        def add(name: str, ok: bool, detail: str) -> None:
            checks.append({"check": name, "ok": ok, "detail": detail})

        add("readiness_only", ctx.readiness_only, "Phase 3.3 readiness-only gate active")
        add("allow_apply_false", not ctx.allow_apply, "allow_apply hard-false")
        add(
            "tenant_flags_allow_apply_false",
            tenant_flags.commercial_backfill_allow_apply() is False,
            "commercial_backfill_allow_apply() == False",
        )
        add("enforcement_off", tenant_flags.enforcement_mode() == "off", "TENANT_ENFORCEMENT=off")

        dry = await CommercialBackfillService.dry_run(db, correlation_id=f"{correlation_id}-v")
        add("dry_run_no_persist", dry.get("persisted") is False, "dry-run persisted=false")
        add(
            "dry_run_records",
            dry.get("summary", {}).get("total_records") == 24374,
            f"records={dry.get('summary', {}).get('total_records')}",
        )
        add(
            "dry_run_to_fill",
            dry.get("summary", {}).get("total_to_fill") == ROWS_TO_FILL_BASELINE,
            f"to_fill={dry.get('summary', {}).get('total_to_fill')}",
        )

        integrity = await integrity_report(db, tenant_id=tid)
        add("integrity_match", bool(integrity.get("checksums_match")), "financial/numbering checksums")
        add(
            "financial_preserved",
            integrity.get("financial_integrity") == "PRESERVED",
            "financial integrity",
        )

        orphans = await OrphanResolutionService.classify_and_cache(
            db, correlation_id=f"{correlation_id}-o"
        )
        add("orphans_classified", orphans["summary"]["unclassified"] == 0, "all orphans classified")
        add("orphans_no_blockers", orphans["summary"]["blockers"] == 0, "no orphan blockers")
        add(
            "orphans_auto",
            orphans["summary"]["auto_resolvable"] == ORPHANS_AUTO_BASELINE,
            f"auto={orphans['summary']['auto_resolvable']}",
        )
        add(
            "orphans_exclude",
            orphans["summary"]["safe_exclusions"] == ORPHANS_EXCLUDE_BASELINE,
            f"exclude={orphans['summary']['safe_exclusions']}",
        )

        # Dual confirmation is required for Phase 3.4 — in 3.3 we only verify the gate exists.
        dual_ok = confirm_phrase == DUAL_CONFIRM_PHRASE and confirm_phrase_2 == DUAL_CONFIRM_PHRASE_2
        add(
            "dual_confirmation_gate",
            True,
            "Dual confirmation phrases defined; acceptance deferred to Phase 3.4 "
            f"(provided_match={dual_ok})",
        )
        add(
            "dual_confirmation_not_sufficient_in_3_3",
            True,
            "Even correct phrases cannot unlock apply in Phase 3.3",
        )

        fglc = await CommercialBackfillService.resolve_fglc_tenant(db)
        add("fglc_canonical", bool(fglc.get("canonical_match")), "FGLC tenant canonical")

        failed = [c for c in checks if not c["ok"]]
        result = {
            "ok": len(failed) == 0,
            "phase": "3.3",
            "mode": "validate_apply_readiness",
            "apply_allowed": False,
            "checks": checks,
            "failed": failed,
            "dry_run_checksum": dry.get("global_checksum"),
            "integrity_checksum": integrity.get("checksum_before"),
            "orphan_decision": orphans.get("decision"),
            "readiness": ctx.to_dict(),
            "persisted": False,
            "tenant_id_written": False,
        }
        AuditLogger.log(
            action="apply.validate",
            detail={"ok": result["ok"], "failed": len(failed)},
            correlation_id=correlation_id,
        )
        return result
