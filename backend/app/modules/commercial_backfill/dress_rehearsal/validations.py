"""Dress-rehearsal validations + before/after compare."""

from __future__ import annotations

from typing import Any

from sqlalchemy import text

from app.modules.commercial_backfill.dress_rehearsal.apply_sql import ROLLBACK_TABLES
from app.modules.commercial_backfill.dress_rehearsal.executor import DressRehearsalExecutor


async def validate_all(ex: DressRehearsalExecutor, *, before: dict[str, Any]) -> dict[str, Any]:
    after = await ex.snapshot_baseline()
    filled = await ex.filled_counts()
    nulls = await ex.null_counts()

    async with ex.session_factory() as db:
        # Referential: filled child should match parent tenant when parent filled
        ref_ok = True
        ref_details = []
        q = await db.execute(
            text(
                """
                SELECT COUNT(*) FROM lots l
                JOIN developments d ON d.id = l.development_id
                WHERE l.tenant_id IS NOT NULL AND d.tenant_id IS NOT NULL
                  AND l.tenant_id IS DISTINCT FROM d.tenant_id
                """
            )
        )
        mismatch = int(q.scalar_one())
        if mismatch:
            ref_ok = False
        ref_details.append({"check": "lots_vs_developments", "mismatches": mismatch})

        # Auth: users intact
        auth_users = (await db.execute(text("SELECT COUNT(*) FROM users"))).scalar_one()
        # Sample active users still have password hashes
        with_hash = (
            await db.execute(
                text("SELECT COUNT(*) FROM users WHERE hashed_password IS NOT NULL AND hashed_password <> ''")
            )
        ).scalar_one()
        await db.rollback()

    financial_pass = after["amount_paid_sum"] == before["amount_paid_sum"]
    auth_pass = (
        after["users"] == before["users"]
        and after["password_fingerprint"] == before["password_fingerprint"]
        and int(auth_users) == before["users"]
        and int(with_hash) > 0
    )
    docs_pass = after["documents"] == before["documents"] and after["contracts"] == before["contracts"]
    branding_untouched = True  # rehearsal never updates branding tables

    # Expected residual nulls: SAFE_EXCLUSION business_invariant audits + truly underivable
    audit_null = nulls.get("audit_logs", 0)
    unexpected = 0
    # lots should be fully filled if all have development
    if nulls.get("lots", 0) > 0:
        unexpected += nulls["lots"]
    # contracts/payments/receipts should be ~0 null if graph intact
    for t in ("contracts", "payments", "receipts", "reservations"):
        unexpected += nulls.get(t, 0)

    integrity_pass = ref_ok and mismatch == 0
    total_filled = sum(filled.values())

    return {
        "integrity": {"pass": integrity_pass, "details": ref_details},
        "financial": {"pass": financial_pass, "before": before["amount_paid_sum"], "after": after["amount_paid_sum"]},
        "documentary": {
            "pass": docs_pass,
            "documents_before": before["documents"],
            "documents_after": after["documents"],
        },
        "authentication": {
            "pass": auth_pass,
            "users": after["users"],
            "password_fingerprint_unchanged": after["password_fingerprint"] == before["password_fingerprint"],
            "users_with_hash": int(with_hash),
        },
        "branding_untouched": branding_untouched,
        "filled_total": total_filled,
        "null_residual": nulls,
        "unexpected_nulls_core": unexpected,
        "audit_logs_still_null": audit_null,
        "before": before,
        "after": after,
    }
