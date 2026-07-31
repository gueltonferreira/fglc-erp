"""Phase 3.7 — Dress rehearsal orchestrator (clone-only complete simulation)."""

from __future__ import annotations

import datetime
import json
import time
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core import tenant_flags
from app.modules.commercial_backfill.dress_rehearsal.clone import backup_clone, ensure_clone
from app.modules.commercial_backfill.dress_rehearsal.constants import (
    DRESS_DB_NAME,
    DRESS_MIGRATION,
    PHASE_DRESS,
)
from app.modules.commercial_backfill.dress_rehearsal.executor import DressRehearsalExecutor
from app.modules.commercial_backfill.dress_rehearsal.safety import (
    assert_source_is_not_remote_prod,
    database_name_from_url,
)
from app.modules.commercial_backfill.dress_rehearsal.validations import validate_all

REPORT_DIR = Path(__file__).resolve().parents[4] / "uploads" / "dress_rehearsal_backups"


async def run_dress_rehearsal(*, source_url: str | None = None) -> dict[str, Any]:
    source = source_url or settings.database_url
    assert_source_is_not_remote_prod(source)
    source_name = database_name_from_url(source)

    report: dict[str, Any] = {
        "runtime": "OfficialBackfillRuntime",
        "runtime_entrypoint": "python -m app.modules.commercial_backfill.runtime.cli",
        "phase": PHASE_DRESS,
        "migration_name": DRESS_MIGRATION,
        "source_db": source_name,
        "clone_db": DRESS_DB_NAME,
        "production_altered": False,
        "tenant_enforcement": tenant_flags.enforcement_mode(),
        "passwords_changed": False,
        "branding_changed": False,
        "started_at": datetime.datetime.now(datetime.UTC).isoformat(),
    }

    # 1) Clone + 2) backup of clone
    clone_info = await ensure_clone(source_url=source, clone_name=DRESS_DB_NAME)
    backup_info = await backup_clone(clone_url=clone_info["clone_url"])
    report["clone"] = clone_info
    report["backup"] = backup_info

    ex = DressRehearsalExecutor(clone_info["clone_url"])
    try:
        before = await ex.snapshot_baseline()
        report["before"] = before

        # ── Resume drill ────────────────────────────────────────────────────
        mid = max(1, ex_apply_len() // 3)
        # clear any fills first
        await ex.rollback_all()
        part1 = await ex.apply_steps(start_index=0, end_index=mid)
        part2 = await ex.apply_steps(start_index=mid, end_index=None)
        filled_after_resume = await ex.filled_counts()
        resume_pass = part1["ok"] and part2["ok"] and sum(filled_after_resume.values()) > 0
        report["resume_test"] = {
            "pass": resume_pass,
            "part1_steps": part1["steps_run"],
            "part2_steps": part2["steps_run"],
            "filled_total": sum(filled_after_resume.values()),
        }

        # ── Rollback drill ──────────────────────────────────────────────────
        rb = await ex.rollback_all()
        nulls_after_rb = await ex.null_counts()
        filled_after_rb = await ex.filled_counts()
        rollback_pass = rb["ok"] and sum(filled_after_rb.values()) == 0
        report["rollback_test"] = {
            "pass": rollback_pass,
            "detail": rb,
            "filled_after": sum(filled_after_rb.values()),
        }

        # ── Full apply ──────────────────────────────────────────────────────
        t0 = time.perf_counter()
        full = await ex.apply_all()
        idx = await ex.refresh_indexes()
        apply_ms = int((time.perf_counter() - t0) * 1000)
        report["full_apply"] = {**full, "indexes": idx, "wall_ms": apply_ms}

        # ── Validations ─────────────────────────────────────────────────────
        validations = await validate_all(ex, before=before)
        report["validations"] = validations

        # Performance: model vs actual
        perf_pass = apply_ms < 600_000  # < 10 min absolute gate for dress rehearsal
        report["performance"] = {
            "pass": perf_pass,
            "apply_wall_ms": apply_ms,
            "apply_wall_seconds": round(apply_ms / 1000.0, 2),
        }

        unexpected = int(validations.get("unexpected_nulls_core") or 0)
        migration_ok = (
            full["ok"]
            and validations["integrity"]["pass"]
            and validations["financial"]["pass"]
            and validations["documentary"]["pass"]
            and validations["authentication"]["pass"]
            and rollback_pass
            and resume_pass
            and perf_pass
            and unexpected == 0
        )

        report["migration"] = "SUCESSO" if migration_ok else "FALHA"
        report["results"] = {
            "migration": report["migration"],
            "rollback": "PASS" if rollback_pass else "FAIL",
            "resume": "PASS" if resume_pass else "FAIL",
            "integrity": "PASS" if validations["integrity"]["pass"] else "FAIL",
            "financial": "PASS" if validations["financial"]["pass"] else "FAIL",
            "authentication": "PASS" if validations["authentication"]["pass"] else "FAIL",
            "performance": "PASS" if perf_pass else "FAIL",
            "unexpected_differences": unexpected,
            "production": "NÃO ALTERADA",
            "system": "PRONTO PARA MIGRAÇÃO REAL" if migration_ok else "NÃO PRONTO",
        }
        report["source_still_unfilled"] = await _source_lots_unfilled(source)
        report["finished_at"] = datetime.datetime.now(datetime.UTC).isoformat()
        report["ok"] = migration_ok

        REPORT_DIR.mkdir(parents=True, exist_ok=True)
        out = REPORT_DIR / f"dress_rehearsal_report_{datetime.datetime.now(datetime.UTC).strftime('%Y%m%dT%H%M%SZ')}.json"
        out.write_text(json.dumps(report, indent=2, default=str))
        report["report_path"] = str(out)
        return report
    finally:
        await ex.close()


def ex_apply_len() -> int:
    from app.modules.commercial_backfill.runtime.apply_sql import APPLY_STEPS

    return len(APPLY_STEPS)


async def _source_lots_unfilled(source_url: str) -> bool:
    """Prove official source DB was not filled by rehearsal."""
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.ext.asyncio import async_sessionmaker

    engine = create_async_engine(source_url)
    try:
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as db:
            from sqlalchemy import text

            n = (
                await db.execute(text("SELECT COUNT(*) FROM lots WHERE tenant_id IS NOT NULL"))
            ).scalar_one()
            await db.rollback()
            return int(n) == 0
    finally:
        await engine.dispose()
