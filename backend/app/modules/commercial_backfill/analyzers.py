"""Read-only SQL analyzers for commercial backfill dry-run (Phase 3.2).

Every query is SELECT-only. Never UPDATE/INSERT/DELETE commercial rows.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import FGLC_TENANT_ID
from app.modules.commercial_backfill.catalog import CatalogEntry, ReadinessState


@dataclass
class TableAnalysis:
    table_name: str
    total: int = 0
    already_filled: int = 0
    to_fill: int = 0
    fglc_proposed: int = 0
    other_tenant_proposed: int = 0
    orphans: int = 0
    conflicts: int = 0
    ambiguities: int = 0
    unexpected_nulls: int = 0
    missing_dependencies: int = 0
    derivation_method: str = ""
    checksum_before: str = ""
    checksum_projected: str = ""
    sample_ids: list[str] = field(default_factory=list)
    state: str = ReadinessState.READY.value
    risk: str = "low"
    notes: str = ""
    rollback_strategy: str = "SET tenant_id = NULL WHERE tenant_id was backfilled (future); Phase 3.2 writes nothing"
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "table_name": self.table_name,
            "total_records": self.total,
            "already_filled": self.already_filled,
            "to_fill": self.to_fill,
            "fglc_proposed": self.fglc_proposed,
            "other_tenant_proposed": self.other_tenant_proposed,
            "orphans": self.orphans,
            "conflicts": self.conflicts,
            "ambiguities": self.ambiguities,
            "unexpected_nulls": self.unexpected_nulls,
            "missing_dependencies": self.missing_dependencies,
            "derivation_method": self.derivation_method,
            "checksum_before": self.checksum_before,
            "checksum_projected": self.checksum_projected,
            "sample_ids_sanitized": self.sample_ids[:5],
            "state": self.state,
            "risk": self.risk,
            "notes": self.notes,
            "rollback_strategy_future": self.rollback_strategy,
            "details": self.details,
        }


def _row_dict(row) -> dict:
    return dict(row._mapping) if row is not None else {}


async def _scalar_map(db: AsyncSession, sql: str, params: dict | None = None) -> dict:
    result = await db.execute(text(sql), params or {})
    row = result.one()
    return {k: (int(v) if v is not None and not isinstance(v, str) else v) for k, v in row._mapping.items()}


async def _sample_ids(db: AsyncSession, sql: str, params: dict | None = None, limit: int = 5) -> list[str]:
    result = await db.execute(text(sql), {**(params or {}), "lim": limit})
    return [str(r[0]) for r in result.fetchall()]


def _decide_state(
    entry: CatalogEntry,
    *,
    conflicts: int,
    orphans: int,
    ambiguities: int,
    unexpected_nulls: int,
    other_tenant: int,
) -> tuple[str, str]:
    if entry.default_state == ReadinessState.OUT_OF_SCOPE:
        return ReadinessState.OUT_OF_SCOPE.value, "none"
    if conflicts > 0 or other_tenant > 0:
        return ReadinessState.BLOCKED.value, "critical"
    if entry.default_state == ReadinessState.REVIEW_REQUIRED:
        if orphans or ambiguities or unexpected_nulls:
            return ReadinessState.REVIEW_REQUIRED.value, "medium"
        return ReadinessState.REVIEW_REQUIRED.value, "low"
    if orphans or ambiguities or unexpected_nulls:
        # orphans block future apply under strict validation
        return ReadinessState.BLOCKED.value if orphans else ReadinessState.REVIEW_REQUIRED.value, (
            "high" if orphans else "medium"
        )
    return ReadinessState.READY.value, "low"


async def analyze_direct_filled(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    table = entry.table_name
    m = await _scalar_map(
        db,
        f"""
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE tenant_id IS NOT NULL)::int AS filled,
          COUNT(*) FILTER (WHERE tenant_id IS NULL)::int AS nulls,
          COUNT(*) FILTER (WHERE tenant_id = :tid)::int AS fglc,
          COUNT(*) FILTER (WHERE tenant_id IS NOT NULL AND tenant_id <> :tid)::int AS other
        FROM {table}
        """,
        {"tid": tid},
    )
    samples = await _sample_ids(
        db, f"SELECT id FROM {table} WHERE tenant_id = :tid ORDER BY id LIMIT :lim", {"tid": tid}
    )
    chk = f"count={m['total']}|filled={m['filled']}|fglc={m['fglc']}|other={m['other']}"
    state, risk = _decide_state(
        entry,
        conflicts=0,
        orphans=0,
        ambiguities=0,
        unexpected_nulls=m["nulls"],
        other_tenant=m["other"],
    )
    return TableAnalysis(
        table_name=table,
        total=m["total"],
        already_filled=m["filled"],
        to_fill=m["nulls"],
        fglc_proposed=m["nulls"],  # would propose FGLC only for nulls; currently 0 expected
        other_tenant_proposed=m["other"],
        unexpected_nulls=m["nulls"],
        derivation_method=entry.derivation.value,
        checksum_before=chk,
        checksum_projected=chk,  # projected identical — no financial/numbering change
        sample_ids=samples,
        state=state if m["other"] == 0 else ReadinessState.BLOCKED.value,
        risk=risk if m["other"] == 0 else "critical",
        notes=entry.notes,
        details={"other_tenant_rows": m["other"]},
    )


async def analyze_lots(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE d.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (WHERE d.tenant_id = :tid)::int AS fglc,
          COUNT(*) FILTER (WHERE d.id IS NOT NULL AND d.tenant_id <> :tid)::int AS other,
          COUNT(*) FILTER (WHERE d.tenant_id IS NULL AND d.id IS NOT NULL)::int AS amb
        FROM lots l
        LEFT JOIN developments d ON d.id = l.development_id
        """,
        {"tid": tid},
    )
    samples = await _sample_ids(
        db,
        """
        SELECT l.id FROM lots l
        JOIN developments d ON d.id = l.development_id
        WHERE d.tenant_id = :tid ORDER BY l.id LIMIT :lim
        """,
        {"tid": tid},
    )
    to_fill = m["total"]  # no column yet — all would receive tenant_id in future
    chk = f"lots={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}|other={m['other']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=m["amb"], unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name="lots",
        total=m["total"],
        already_filled=0,
        to_fill=to_fill,
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        ambiguities=m["amb"],
        missing_dependencies=m["orphans"],
        derivation_method="via_development",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=samples,
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_multi_lot_client(
    db: AsyncSession,
    entry: CatalogEntry,
    tid: UUID,
    *,
    table: str,
    lot_col: str = "lot_id",
    client_col: str = "client_id",
) -> TableAnalysis:
    """Reservations / contracts: derive via lot→dev; conflict if client.tenant_id differs."""
    m = await _scalar_map(
        db,
        f"""
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE l.id IS NULL OR d.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (
            WHERE d.tenant_id IS NOT NULL AND cl.tenant_id IS NOT NULL
              AND d.tenant_id IS DISTINCT FROM cl.tenant_id
          )::int AS conflicts,
          COUNT(*) FILTER (WHERE d.tenant_id = :tid)::int AS fglc_via_lot,
          COUNT(*) FILTER (
            WHERE d.tenant_id = :tid
              AND (cl.tenant_id IS NULL OR cl.tenant_id = :tid)
          )::int AS fglc_clean,
          COUNT(*) FILTER (
            WHERE d.id IS NOT NULL AND d.tenant_id IS NOT NULL AND d.tenant_id <> :tid
          )::int AS other
        FROM {table} t
        LEFT JOIN lots l ON l.id = t.{lot_col}
        LEFT JOIN developments d ON d.id = l.development_id
        LEFT JOIN clients cl ON cl.id = t.{client_col}
        """,
        {"tid": tid},
    )
    samples = await _sample_ids(
        db,
        f"""
        SELECT t.id FROM {table} t
        JOIN lots l ON l.id = t.{lot_col}
        JOIN developments d ON d.id = l.development_id
        WHERE d.tenant_id = :tid ORDER BY t.id LIMIT :lim
        """,
        {"tid": tid},
    )
    chk = (
        f"{table}={m['total']}|fglc={m['fglc_clean']}|conflicts={m['conflicts']}|"
        f"orphans={m['orphans']}|other={m['other']}"
    )
    state, risk = _decide_state(
        entry,
        conflicts=m["conflicts"],
        orphans=m["orphans"],
        ambiguities=0,
        unexpected_nulls=0,
        other_tenant=m["other"],
    )
    return TableAnalysis(
        table_name=table,
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc_clean"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        conflicts=m["conflicts"],
        missing_dependencies=m["orphans"],
        derivation_method="via_lot_development+client_check",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=samples,
        state=state,
        risk=risk,
        notes=entry.notes,
        details={"fglc_via_lot": m["fglc_via_lot"]},
    )


async def analyze_leads(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE d.id IS NULL AND cl.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (
            WHERE d.tenant_id IS NOT NULL AND cl.tenant_id IS NOT NULL
              AND d.tenant_id IS DISTINCT FROM cl.tenant_id
          )::int AS conflicts,
          COUNT(*) FILTER (
            WHERE COALESCE(d.tenant_id, cl.tenant_id) = :tid
              AND NOT (
                d.tenant_id IS NOT NULL AND cl.tenant_id IS NOT NULL
                AND d.tenant_id IS DISTINCT FROM cl.tenant_id
              )
          )::int AS fglc,
          COUNT(*) FILTER (
            WHERE COALESCE(d.tenant_id, cl.tenant_id) IS NOT NULL
              AND COALESCE(d.tenant_id, cl.tenant_id) <> :tid
              AND NOT (
                d.tenant_id IS NOT NULL AND cl.tenant_id IS NOT NULL
                AND d.tenant_id IS DISTINCT FROM cl.tenant_id
              )
          )::int AS other,
          COUNT(*) FILTER (
            WHERE d.id IS NULL AND cl.id IS NOT NULL
          )::int AS client_only,
          COUNT(*) FILTER (
            WHERE d.id IS NOT NULL AND cl.id IS NULL
          )::int AS dev_only
        FROM leads ld
        LEFT JOIN developments d ON d.id = ld.development_id
        LEFT JOIN clients cl ON cl.id = ld.client_id
        """,
        {"tid": tid},
    )
    samples = await _sample_ids(
        db,
        """
        SELECT ld.id FROM leads ld
        LEFT JOIN developments d ON d.id = ld.development_id
        LEFT JOIN clients cl ON cl.id = ld.client_id
        WHERE COALESCE(d.tenant_id, cl.tenant_id) = :tid
        ORDER BY ld.id LIMIT :lim
        """,
        {"tid": tid},
    )
    chk = f"leads={m['total']}|fglc={m['fglc']}|conflicts={m['conflicts']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry,
        conflicts=m["conflicts"],
        orphans=m["orphans"],
        ambiguities=0,
        unexpected_nulls=0,
        other_tenant=m["other"],
    )
    return TableAnalysis(
        table_name="leads",
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        conflicts=m["conflicts"],
        missing_dependencies=m["orphans"],
        derivation_method="via_development_or_client",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=samples,
        state=state,
        risk=risk,
        notes=entry.notes,
        details={"client_only": m["client_only"], "dev_only": m["dev_only"]},
    )


async def analyze_workflow_instances(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (
            WHERE d.id IS NULL AND l.id IS NULL AND cl.id IS NULL
          )::int AS orphans,
          COUNT(*) FILTER (
            WHERE (
              SELECT COUNT(DISTINCT x) FROM (VALUES
                (d.tenant_id), (ld.tenant_id), (cl.tenant_id)
              ) AS v(x) WHERE x IS NOT NULL
            ) > 1
          )::int AS conflicts,
          COUNT(*) FILTER (
            WHERE COALESCE(d.tenant_id, ld.tenant_id, cl.tenant_id) = :tid
              AND (
                SELECT COUNT(DISTINCT x) FROM (VALUES
                  (d.tenant_id), (ld.tenant_id), (cl.tenant_id)
                ) AS v(x) WHERE x IS NOT NULL
              ) <= 1
          )::int AS fglc,
          COUNT(*) FILTER (
            WHERE COALESCE(d.tenant_id, ld.tenant_id, cl.tenant_id) IS NOT NULL
              AND COALESCE(d.tenant_id, ld.tenant_id, cl.tenant_id) <> :tid
              AND (
                SELECT COUNT(DISTINCT x) FROM (VALUES
                  (d.tenant_id), (ld.tenant_id), (cl.tenant_id)
                ) AS v(x) WHERE x IS NOT NULL
              ) <= 1
          )::int AS other
        FROM workflow_instances w
        LEFT JOIN developments d ON d.id = w.development_id
        LEFT JOIN lots l ON l.id = w.lot_id
        LEFT JOIN developments ld ON ld.id = l.development_id
        LEFT JOIN clients cl ON cl.id = w.client_id
        """,
        {"tid": tid},
    )
    samples = await _sample_ids(
        db,
        """
        SELECT w.id FROM workflow_instances w
        LEFT JOIN developments d ON d.id = w.development_id
        LEFT JOIN lots l ON l.id = w.lot_id
        LEFT JOIN developments ld ON ld.id = l.development_id
        LEFT JOIN clients cl ON cl.id = w.client_id
        WHERE COALESCE(d.tenant_id, ld.tenant_id, cl.tenant_id) = :tid
        ORDER BY w.id LIMIT :lim
        """,
        {"tid": tid},
    )
    chk = f"wf={m['total']}|fglc={m['fglc']}|conflicts={m['conflicts']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry,
        conflicts=m["conflicts"],
        orphans=m["orphans"],
        ambiguities=0,
        unexpected_nulls=0,
        other_tenant=m["other"],
    )
    return TableAnalysis(
        table_name="workflow_instances",
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        conflicts=m["conflicts"],
        missing_dependencies=m["orphans"],
        derivation_method="via_development_lot_client",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=samples,
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_payments(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE c.id IS NULL OR l.id IS NULL OR d.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (WHERE d.tenant_id = :tid)::int AS fglc,
          COUNT(*) FILTER (WHERE d.id IS NOT NULL AND d.tenant_id <> :tid)::int AS other
        FROM payments p
        LEFT JOIN contracts c ON c.id = p.contract_id
        LEFT JOIN lots l ON l.id = c.lot_id
        LEFT JOIN developments d ON d.id = l.development_id
        """,
        {"tid": tid},
    )
    samples = await _sample_ids(
        db,
        """
        SELECT p.id FROM payments p
        JOIN contracts c ON c.id = p.contract_id
        JOIN lots l ON l.id = c.lot_id
        JOIN developments d ON d.id = l.development_id
        WHERE d.tenant_id = :tid ORDER BY p.id LIMIT :lim
        """,
        {"tid": tid},
    )
    chk = f"payments={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}|other={m['other']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=0, unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name="payments",
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        missing_dependencies=m["orphans"],
        derivation_method="via_contract_lot_development",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=samples,
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_receipts(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (
            WHERE p.id IS NULL OR c.id IS NULL OR l.id IS NULL OR d.id IS NULL
          )::int AS orphans,
          COUNT(*) FILTER (WHERE d.tenant_id = :tid)::int AS fglc,
          COUNT(*) FILTER (WHERE d.id IS NOT NULL AND d.tenant_id <> :tid)::int AS other
        FROM receipts r
        LEFT JOIN payments p ON p.id = r.payment_id
        LEFT JOIN contracts c ON c.id = p.contract_id
        LEFT JOIN lots l ON l.id = c.lot_id
        LEFT JOIN developments d ON d.id = l.development_id
        """,
        {"tid": tid},
    )
    samples = await _sample_ids(
        db,
        """
        SELECT r.id FROM receipts r
        JOIN payments p ON p.id = r.payment_id
        JOIN contracts c ON c.id = p.contract_id
        JOIN lots l ON l.id = c.lot_id
        JOIN developments d ON d.id = l.development_id
        WHERE d.tenant_id = :tid ORDER BY r.id LIMIT :lim
        """,
        {"tid": tid},
    )
    chk = f"receipts={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}|other={m['other']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=0, unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name="receipts",
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        missing_dependencies=m["orphans"],
        derivation_method="via_payment_contract_lot_development",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=samples,
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_documents(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        WITH derived AS (
          SELECT
            doc.id,
            CASE
              WHEN doc.development_id IS NOT NULL THEN d.tenant_id
              WHEN doc.client_id IS NOT NULL THEN cl.tenant_id
              WHEN doc.lot_id IS NOT NULL THEN ld.tenant_id
              WHEN doc.contract_id IS NOT NULL THEN cd.tenant_id
              WHEN doc.payment_id IS NOT NULL THEN pd.tenant_id
              WHEN doc.receipt_id IS NOT NULL THEN rd.tenant_id
              ELSE NULL
            END AS proposed
          FROM documents doc
          LEFT JOIN developments d ON d.id = doc.development_id
          LEFT JOIN clients cl ON cl.id = doc.client_id
          LEFT JOIN lots l ON l.id = doc.lot_id
          LEFT JOIN developments ld ON ld.id = l.development_id
          LEFT JOIN contracts c ON c.id = doc.contract_id
          LEFT JOIN lots clt ON clt.id = c.lot_id
          LEFT JOIN developments cd ON cd.id = clt.development_id
          LEFT JOIN payments p ON p.id = doc.payment_id
          LEFT JOIN contracts pc ON pc.id = p.contract_id
          LEFT JOIN lots pl ON pl.id = pc.lot_id
          LEFT JOIN developments pd ON pd.id = pl.development_id
          LEFT JOIN receipts r ON r.id = doc.receipt_id
          LEFT JOIN payments rp ON rp.id = r.payment_id
          LEFT JOIN contracts rc ON rc.id = rp.contract_id
          LEFT JOIN lots rl ON rl.id = rc.lot_id
          LEFT JOIN developments rd ON rd.id = rl.development_id
        )
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE proposed IS NULL)::int AS orphans,
          COUNT(*) FILTER (WHERE proposed = :tid)::int AS fglc,
          COUNT(*) FILTER (WHERE proposed IS NOT NULL AND proposed <> :tid)::int AS other
        FROM derived
        """,
        {"tid": tid},
    )
    samples = await _sample_ids(
        db,
        """
        SELECT doc.id FROM documents doc
        LEFT JOIN developments d ON d.id = doc.development_id
        WHERE d.tenant_id = :tid ORDER BY doc.id LIMIT :lim
        """,
        {"tid": tid},
    )
    chk = f"documents={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}|other={m['other']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=0, unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name="documents",
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        missing_dependencies=m["orphans"],
        derivation_method="via_document_owner",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=samples,
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_via_lead(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    table = entry.table_name
    m = await _scalar_map(
        db,
        f"""
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE ld.id IS NULL OR (d.id IS NULL AND cl.id IS NULL))::int AS orphans,
          COUNT(*) FILTER (
            WHERE d.tenant_id IS NOT NULL AND cl.tenant_id IS NOT NULL
              AND d.tenant_id IS DISTINCT FROM cl.tenant_id
          )::int AS conflicts,
          COUNT(*) FILTER (
            WHERE COALESCE(d.tenant_id, cl.tenant_id) = :tid
              AND NOT (
                d.tenant_id IS NOT NULL AND cl.tenant_id IS NOT NULL
                AND d.tenant_id IS DISTINCT FROM cl.tenant_id
              )
          )::int AS fglc,
          COUNT(*) FILTER (
            WHERE COALESCE(d.tenant_id, cl.tenant_id) IS NOT NULL
              AND COALESCE(d.tenant_id, cl.tenant_id) <> :tid
              AND NOT (
                d.tenant_id IS NOT NULL AND cl.tenant_id IS NOT NULL
                AND d.tenant_id IS DISTINCT FROM cl.tenant_id
              )
          )::int AS other
        FROM {table} t
        LEFT JOIN leads ld ON ld.id = t.lead_id
        LEFT JOIN developments d ON d.id = ld.development_id
        LEFT JOIN clients cl ON cl.id = ld.client_id
        """,
        {"tid": tid},
    )
    chk = f"{table}={m['total']}|fglc={m['fglc']}|conflicts={m['conflicts']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry,
        conflicts=m["conflicts"],
        orphans=m["orphans"],
        ambiguities=0,
        unexpected_nulls=0,
        other_tenant=m["other"],
    )
    return TableAnalysis(
        table_name=table,
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        conflicts=m["conflicts"],
        missing_dependencies=m["orphans"],
        derivation_method="via_lead",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_via_development_fk(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    table = entry.table_name
    m = await _scalar_map(
        db,
        f"""
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE d.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (WHERE d.tenant_id = :tid)::int AS fglc,
          COUNT(*) FILTER (WHERE d.id IS NOT NULL AND d.tenant_id <> :tid)::int AS other
        FROM {table} t
        LEFT JOIN developments d ON d.id = t.development_id
        """,
        {"tid": tid},
    )
    chk = f"{table}={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=0, unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name=table,
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        missing_dependencies=m["orphans"],
        derivation_method="via_development",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_via_settlement(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE s.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (WHERE s.tenant_id = :tid)::int AS fglc,
          COUNT(*) FILTER (WHERE s.id IS NOT NULL AND s.tenant_id <> :tid)::int AS other
        FROM settlement_payments t
        LEFT JOIN settlement_obligations s ON s.id = t.settlement_id
        """,
        {"tid": tid},
    )
    chk = f"settlement_payments={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=0, unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name="settlement_payments",
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        missing_dependencies=m["orphans"],
        derivation_method="via_settlement",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_settlement_payment_attachments(
    db: AsyncSession, entry: CatalogEntry, tid: UUID
) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE s.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (WHERE s.tenant_id = :tid)::int AS fglc,
          COUNT(*) FILTER (WHERE s.id IS NOT NULL AND s.tenant_id <> :tid)::int AS other
        FROM settlement_payment_attachments a
        LEFT JOIN settlement_payments p ON p.id = a.payment_id
        LEFT JOIN settlement_obligations s ON s.id = p.settlement_id
        """,
        {"tid": tid},
    )
    chk = f"spa={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=0, unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name=entry.table_name,
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        missing_dependencies=m["orphans"],
        derivation_method="via_settlement_payment",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_via_obligation(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    table = entry.table_name
    m = await _scalar_map(
        db,
        f"""
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE o.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (WHERE o.tenant_id = :tid)::int AS fglc,
          COUNT(*) FILTER (WHERE o.id IS NOT NULL AND o.tenant_id <> :tid)::int AS other
        FROM {table} t
        LEFT JOIN development_financial_obligations o ON o.id = t.obligation_id
        """,
        {"tid": tid},
    )
    chk = f"{table}={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=0, unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name=table,
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        missing_dependencies=m["orphans"],
        derivation_method="via_obligation",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_obligation_payment_attachments(
    db: AsyncSession, entry: CatalogEntry, tid: UUID
) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE o.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (WHERE o.tenant_id = :tid)::int AS fglc,
          COUNT(*) FILTER (WHERE o.id IS NOT NULL AND o.tenant_id <> :tid)::int AS other
        FROM development_obligation_payment_attachments a
        LEFT JOIN development_obligation_payments p ON p.id = a.payment_id
        LEFT JOIN development_financial_obligations o ON o.id = p.obligation_id
        """,
        {"tid": tid},
    )
    chk = f"dopa={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=0, unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name=entry.table_name,
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        missing_dependencies=m["orphans"],
        derivation_method="via_obligation_payment",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_settlement_verify(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    """Already has tenant_id; validate consistency with related entities."""
    base = await analyze_direct_filled(db, entry, tid)
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*) FILTER (
            WHERE s.tenant_id IS DISTINCT FROM d.tenant_id
               OR (cl.id IS NOT NULL AND s.tenant_id IS DISTINCT FROM cl.tenant_id)
          )::int AS conflicts
        FROM settlement_obligations s
        LEFT JOIN developments d ON d.id = s.development_id
        LEFT JOIN clients cl ON cl.id = s.client_id
        """,
    )
    base.conflicts = m["conflicts"]
    base.derivation_method = "direct_column+consistency_check"
    if m["conflicts"]:
        base.state = ReadinessState.BLOCKED.value
        base.risk = "critical"
    base.details["consistency_conflicts"] = m["conflicts"]
    base.checksum_before = f"{base.checksum_before}|conflicts={m['conflicts']}"
    base.checksum_projected = base.checksum_before
    return base


async def analyze_receivables(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (
            WHERE c.id IS NULL AND cl.id IS NULL AND l.id IS NULL
          )::int AS orphans,
          COUNT(*) FILTER (
            WHERE (
              SELECT COUNT(DISTINCT x) FROM (VALUES
                (cd.tenant_id), (cl.tenant_id), (ld.tenant_id)
              ) AS v(x) WHERE x IS NOT NULL
            ) > 1
          )::int AS conflicts,
          COUNT(*) FILTER (
            WHERE COALESCE(cd.tenant_id, cl.tenant_id, ld.tenant_id) = :tid
              AND (
                SELECT COUNT(DISTINCT x) FROM (VALUES
                  (cd.tenant_id), (cl.tenant_id), (ld.tenant_id)
                ) AS v(x) WHERE x IS NOT NULL
              ) <= 1
          )::int AS fglc,
          COUNT(*) FILTER (
            WHERE COALESCE(cd.tenant_id, cl.tenant_id, ld.tenant_id) IS NOT NULL
              AND COALESCE(cd.tenant_id, cl.tenant_id, ld.tenant_id) <> :tid
              AND (
                SELECT COUNT(DISTINCT x) FROM (VALUES
                  (cd.tenant_id), (cl.tenant_id), (ld.tenant_id)
                ) AS v(x) WHERE x IS NOT NULL
              ) <= 1
          )::int AS other
        FROM receivables r
        LEFT JOIN contracts c ON c.id = r.contract_id
        LEFT JOIN lots clt ON clt.id = c.lot_id
        LEFT JOIN developments cd ON cd.id = clt.development_id
        LEFT JOIN clients cl ON cl.id = r.client_id
        LEFT JOIN lots l ON l.id = r.lot_id
        LEFT JOIN developments ld ON ld.id = l.development_id
        """,
        {"tid": tid},
    )
    chk = f"receivables={m['total']}|fglc={m['fglc']}|conflicts={m['conflicts']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry,
        conflicts=m["conflicts"],
        orphans=m["orphans"],
        ambiguities=0,
        unexpected_nulls=0,
        other_tenant=m["other"],
    )
    return TableAnalysis(
        table_name="receivables",
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        conflicts=m["conflicts"],
        missing_dependencies=m["orphans"],
        derivation_method="via_contract_client_lot",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_financial_events(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE c.id IS NULL AND p.id IS NULL AND r.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (WHERE COALESCE(cd.tenant_id, pd.tenant_id, rd.tenant_id) = :tid)::int AS fglc,
          COUNT(*) FILTER (
            WHERE COALESCE(cd.tenant_id, pd.tenant_id, rd.tenant_id) IS NOT NULL
              AND COALESCE(cd.tenant_id, pd.tenant_id, rd.tenant_id) <> :tid
          )::int AS other
        FROM financial_events fe
        LEFT JOIN contracts c ON c.id = fe.contract_id
        LEFT JOIN lots cl ON cl.id = c.lot_id
        LEFT JOIN developments cd ON cd.id = cl.development_id
        LEFT JOIN payments p ON p.id = fe.payment_id
        LEFT JOIN contracts pc ON pc.id = p.contract_id
        LEFT JOIN lots pl ON pl.id = pc.lot_id
        LEFT JOIN developments pd ON pd.id = pl.development_id
        LEFT JOIN receipts r ON r.id = fe.receipt_id
        LEFT JOIN payments rp ON rp.id = r.payment_id
        LEFT JOIN contracts rc ON rc.id = rp.contract_id
        LEFT JOIN lots rl ON rl.id = rc.lot_id
        LEFT JOIN developments rd ON rd.id = rl.development_id
        """,
        {"tid": tid},
    )
    chk = f"fe={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}|other={m['other']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=0, unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name="financial_events",
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        missing_dependencies=m["orphans"],
        derivation_method="via_contract_payment_receipt",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_payment_allocations(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE p.id IS NULL OR c.id IS NULL OR d.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (WHERE d.tenant_id = :tid)::int AS fglc,
          COUNT(*) FILTER (WHERE d.id IS NOT NULL AND d.tenant_id <> :tid)::int AS other
        FROM payment_allocations a
        LEFT JOIN payments p ON p.id = a.payment_id
        LEFT JOIN contracts c ON c.id = p.contract_id
        LEFT JOIN lots l ON l.id = c.lot_id
        LEFT JOIN developments d ON d.id = l.development_id
        """,
        {"tid": tid},
    )
    chk = f"alloc={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=0, unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name="payment_allocations",
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        missing_dependencies=m["orphans"],
        derivation_method="via_payment_contract",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_cash_sessions(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE u.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (WHERE u.tenant_id = :tid)::int AS fglc,
          COUNT(*) FILTER (WHERE u.id IS NOT NULL AND u.tenant_id <> :tid)::int AS other
        FROM cash_sessions cs
        LEFT JOIN users u ON u.id = cs.opened_by_id
        """,
        {"tid": tid},
    )
    chk = f"cash={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=0, unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name="cash_sessions",
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        missing_dependencies=m["orphans"],
        derivation_method="via_user",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_post_sale_services(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE cl.id IS NULL AND l.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (
            WHERE cl.tenant_id IS NOT NULL AND ld.tenant_id IS NOT NULL
              AND cl.tenant_id IS DISTINCT FROM ld.tenant_id
          )::int AS conflicts,
          COUNT(*) FILTER (
            WHERE COALESCE(cl.tenant_id, ld.tenant_id) = :tid
              AND NOT (
                cl.tenant_id IS NOT NULL AND ld.tenant_id IS NOT NULL
                AND cl.tenant_id IS DISTINCT FROM ld.tenant_id
              )
          )::int AS fglc,
          COUNT(*) FILTER (
            WHERE COALESCE(cl.tenant_id, ld.tenant_id) IS NOT NULL
              AND COALESCE(cl.tenant_id, ld.tenant_id) <> :tid
              AND NOT (
                cl.tenant_id IS NOT NULL AND ld.tenant_id IS NOT NULL
                AND cl.tenant_id IS DISTINCT FROM ld.tenant_id
              )
          )::int AS other
        FROM post_sale_services s
        LEFT JOIN clients cl ON cl.id = s.client_id
        LEFT JOIN lots l ON l.id = s.lot_id
        LEFT JOIN developments ld ON ld.id = l.development_id
        """,
        {"tid": tid},
    )
    chk = f"pss={m['total']}|fglc={m['fglc']}|conflicts={m['conflicts']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry,
        conflicts=m["conflicts"],
        orphans=m["orphans"],
        ambiguities=0,
        unexpected_nulls=0,
        other_tenant=m["other"],
    )
    return TableAnalysis(
        table_name="post_sale_services",
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        conflicts=m["conflicts"],
        missing_dependencies=m["orphans"],
        derivation_method="via_client_or_lot",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_post_sale_charges(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE s.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (WHERE COALESCE(cl.tenant_id, ld.tenant_id) = :tid)::int AS fglc,
          COUNT(*) FILTER (
            WHERE COALESCE(cl.tenant_id, ld.tenant_id) IS NOT NULL
              AND COALESCE(cl.tenant_id, ld.tenant_id) <> :tid
          )::int AS other
        FROM post_sale_charges c
        LEFT JOIN post_sale_services s ON s.id = c.service_id
        LEFT JOIN clients cl ON cl.id = s.client_id
        LEFT JOIN lots l ON l.id = s.lot_id
        LEFT JOIN developments ld ON ld.id = l.development_id
        """,
        {"tid": tid},
    )
    chk = f"psc={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=0, unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name="post_sale_charges",
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        missing_dependencies=m["orphans"],
        derivation_method="via_post_sale_service",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_post_sale_receipts(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE c.id IS NULL OR s.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (WHERE COALESCE(cl.tenant_id, ld.tenant_id) = :tid)::int AS fglc,
          COUNT(*) FILTER (
            WHERE COALESCE(cl.tenant_id, ld.tenant_id) IS NOT NULL
              AND COALESCE(cl.tenant_id, ld.tenant_id) <> :tid
          )::int AS other
        FROM post_sale_receipts r
        LEFT JOIN post_sale_charges c ON c.id = r.charge_id
        LEFT JOIN post_sale_services s ON s.id = c.service_id
        LEFT JOIN clients cl ON cl.id = s.client_id
        LEFT JOIN lots l ON l.id = s.lot_id
        LEFT JOIN developments ld ON ld.id = l.development_id
        """,
        {"tid": tid},
    )
    chk = f"psr={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=0, unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name="post_sale_receipts",
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        missing_dependencies=m["orphans"],
        derivation_method="via_post_sale_charge",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_sale_documentation_items(
    db: AsyncSession, entry: CatalogEntry, tid: UUID
) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE w.id IS NULL AND c.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (
            WHERE COALESCE(d.tenant_id, ld.tenant_id, cd.tenant_id, cl.tenant_id) = :tid
          )::int AS fglc,
          COUNT(*) FILTER (
            WHERE COALESCE(d.tenant_id, ld.tenant_id, cd.tenant_id, cl.tenant_id) IS NOT NULL
              AND COALESCE(d.tenant_id, ld.tenant_id, cd.tenant_id, cl.tenant_id) <> :tid
          )::int AS other
        FROM sale_documentation_items i
        LEFT JOIN workflow_instances w ON w.id = i.workflow_instance_id
        LEFT JOIN developments d ON d.id = w.development_id
        LEFT JOIN lots wl ON wl.id = w.lot_id
        LEFT JOIN developments ld ON ld.id = wl.development_id
        LEFT JOIN contracts c ON c.id = i.contract_id
        LEFT JOIN lots clt ON clt.id = c.lot_id
        LEFT JOIN developments cd ON cd.id = clt.development_id
        LEFT JOIN clients cl ON cl.id = w.client_id
        """,
        {"tid": tid},
    )
    chk = f"sdi={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=0, unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name="sale_documentation_items",
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        missing_dependencies=m["orphans"],
        derivation_method="via_workflow_or_contract",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_sale_documentation_attachments(
    db: AsyncSession, entry: CatalogEntry, tid: UUID
) -> TableAnalysis:
    return await _analyze_via_doc_item(db, entry, tid, "sale_documentation_attachments")


async def analyze_sale_documentation_events(
    db: AsyncSession, entry: CatalogEntry, tid: UUID
) -> TableAnalysis:
    return await _analyze_via_doc_item(db, entry, tid, "sale_documentation_events")


async def _analyze_via_doc_item(
    db: AsyncSession, entry: CatalogEntry, tid: UUID, table: str
) -> TableAnalysis:
    m = await _scalar_map(
        db,
        f"""
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE i.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (
            WHERE COALESCE(d.tenant_id, ld.tenant_id, cd.tenant_id) = :tid
          )::int AS fglc,
          COUNT(*) FILTER (
            WHERE COALESCE(d.tenant_id, ld.tenant_id, cd.tenant_id) IS NOT NULL
              AND COALESCE(d.tenant_id, ld.tenant_id, cd.tenant_id) <> :tid
          )::int AS other
        FROM {table} t
        LEFT JOIN sale_documentation_items i ON i.id = t.documentation_item_id
        LEFT JOIN workflow_instances w ON w.id = i.workflow_instance_id
        LEFT JOIN developments d ON d.id = w.development_id
        LEFT JOIN lots wl ON wl.id = w.lot_id
        LEFT JOIN developments ld ON ld.id = wl.development_id
        LEFT JOIN contracts c ON c.id = i.contract_id
        LEFT JOIN lots clt ON clt.id = c.lot_id
        LEFT JOIN developments cd ON cd.id = clt.development_id
        """,
        {"tid": tid},
    )
    chk = f"{table}={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=0, unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name=table,
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        missing_dependencies=m["orphans"],
        derivation_method="via_documentation_item",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_workflow_transitions(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE w.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (
            WHERE COALESCE(d.tenant_id, ld.tenant_id, cl.tenant_id) = :tid
          )::int AS fglc,
          COUNT(*) FILTER (
            WHERE COALESCE(d.tenant_id, ld.tenant_id, cl.tenant_id) IS NOT NULL
              AND COALESCE(d.tenant_id, ld.tenant_id, cl.tenant_id) <> :tid
          )::int AS other
        FROM workflow_transitions t
        LEFT JOIN workflow_instances w ON w.id = t.workflow_instance_id
        LEFT JOIN developments d ON d.id = w.development_id
        LEFT JOIN lots l ON l.id = w.lot_id
        LEFT JOIN developments ld ON ld.id = l.development_id
        LEFT JOIN clients cl ON cl.id = w.client_id
        """,
        {"tid": tid},
    )
    chk = f"wt={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=0, unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name="workflow_transitions",
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        missing_dependencies=m["orphans"],
        derivation_method="via_workflow",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_workflow_transition_documents(
    db: AsyncSession, entry: CatalogEntry, tid: UUID
) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE t.id IS NULL OR w.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (
            WHERE COALESCE(d.tenant_id, ld.tenant_id, cl.tenant_id) = :tid
          )::int AS fglc,
          COUNT(*) FILTER (
            WHERE COALESCE(d.tenant_id, ld.tenant_id, cl.tenant_id) IS NOT NULL
              AND COALESCE(d.tenant_id, ld.tenant_id, cl.tenant_id) <> :tid
          )::int AS other
        FROM workflow_transition_documents td
        LEFT JOIN workflow_transitions t ON t.id = td.workflow_transition_id
        LEFT JOIN workflow_instances w ON w.id = t.workflow_instance_id
        LEFT JOIN developments d ON d.id = w.development_id
        LEFT JOIN lots l ON l.id = w.lot_id
        LEFT JOIN developments ld ON ld.id = l.development_id
        LEFT JOIN clients cl ON cl.id = w.client_id
        """,
        {"tid": tid},
    )
    chk = f"wtd={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=0, unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name="workflow_transition_documents",
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        missing_dependencies=m["orphans"],
        derivation_method="via_workflow_transition",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_workflow_event_log(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    m = await _scalar_map(
        db,
        """
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (
            WHERE e.aggregate_type = 'workflow_instance' AND w.id IS NULL
          )::int AS orphans,
          COUNT(*) FILTER (
            WHERE e.aggregate_type = 'workflow_instance'
              AND COALESCE(d.tenant_id, ld.tenant_id, cl.tenant_id) = :tid
          )::int AS fglc,
          COUNT(*) FILTER (
            WHERE e.aggregate_type = 'workflow_instance'
              AND COALESCE(d.tenant_id, ld.tenant_id, cl.tenant_id) IS NOT NULL
              AND COALESCE(d.tenant_id, ld.tenant_id, cl.tenant_id) <> :tid
          )::int AS other,
          COUNT(*) FILTER (WHERE e.aggregate_type <> 'workflow_instance' OR e.aggregate_type IS NULL)::int AS amb
        FROM workflow_event_log e
        LEFT JOIN workflow_instances w
          ON w.id = e.aggregate_id AND e.aggregate_type = 'workflow_instance'
        LEFT JOIN developments d ON d.id = w.development_id
        LEFT JOIN lots l ON l.id = w.lot_id
        LEFT JOIN developments ld ON ld.id = l.development_id
        LEFT JOIN clients cl ON cl.id = w.client_id
        """,
        {"tid": tid},
    )
    chk = f"wel={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}|amb={m['amb']}"
    state, risk = _decide_state(
        entry,
        conflicts=0,
        orphans=m["orphans"],
        ambiguities=m["amb"],
        unexpected_nulls=0,
        other_tenant=m["other"],
    )
    return TableAnalysis(
        table_name="workflow_event_log",
        total=m["total"],
        already_filled=0,
        to_fill=m["fglc"] + m["other"],  # only workflow_instance aggregates projectable
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        ambiguities=m["amb"],
        missing_dependencies=m["orphans"],
        derivation_method="via_workflow_aggregate",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_via_user(db: AsyncSession, entry: CatalogEntry, tid: UUID, *, user_col: str) -> TableAnalysis:
    table = entry.table_name
    m = await _scalar_map(
        db,
        f"""
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE u.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (WHERE u.tenant_id = :tid)::int AS fglc,
          COUNT(*) FILTER (WHERE u.id IS NOT NULL AND u.tenant_id <> :tid)::int AS other
        FROM {table} t
        LEFT JOIN users u ON u.id = t.{user_col}
        """,
        {"tid": tid},
    )
    chk = f"{table}={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=0, unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name=table,
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        missing_dependencies=m["orphans"],
        derivation_method="via_user",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_approval_requests(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    return await analyze_via_user(db, entry, tid, user_col="requested_by_id")


async def analyze_audit_logs(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    return await analyze_via_user(db, entry, tid, user_col="user_id")


async def analyze_via_approval_request(
    db: AsyncSession, entry: CatalogEntry, tid: UUID
) -> TableAnalysis:
    table = entry.table_name
    m = await _scalar_map(
        db,
        f"""
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE ar.id IS NULL OR u.id IS NULL)::int AS orphans,
          COUNT(*) FILTER (WHERE u.tenant_id = :tid)::int AS fglc,
          COUNT(*) FILTER (WHERE u.id IS NOT NULL AND u.tenant_id <> :tid)::int AS other
        FROM {table} t
        LEFT JOIN approval_requests ar ON ar.id = t.request_id
        LEFT JOIN users u ON u.id = ar.requested_by_id
        """,
        {"tid": tid},
    )
    chk = f"{table}={m['total']}|fglc={m['fglc']}|orphans={m['orphans']}"
    state, risk = _decide_state(
        entry, conflicts=0, orphans=m["orphans"], ambiguities=0, unexpected_nulls=0, other_tenant=m["other"]
    )
    return TableAnalysis(
        table_name=table,
        total=m["total"],
        already_filled=0,
        to_fill=m["total"],
        fglc_proposed=m["fglc"],
        other_tenant_proposed=m["other"],
        orphans=m["orphans"],
        missing_dependencies=m["orphans"],
        derivation_method="via_approval_request",
        checksum_before=chk,
        checksum_projected=chk,
        sample_ids=[],
        state=state,
        risk=risk,
        notes=entry.notes,
    )


async def analyze_virtual(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    return TableAnalysis(
        table_name=entry.table_name,
        total=0,
        derivation_method=entry.derivation.value,
        checksum_before="n/a",
        checksum_projected="n/a",
        state=ReadinessState.OUT_OF_SCOPE.value,
        risk="none",
        notes=entry.notes,
    )


async def analyze_out_of_scope(db: AsyncSession, entry: CatalogEntry, tid: UUID) -> TableAnalysis:
    return TableAnalysis(
        table_name=entry.table_name,
        total=0,
        derivation_method="none",
        checksum_before="n/a",
        checksum_projected="n/a",
        state=ReadinessState.OUT_OF_SCOPE.value,
        risk="none",
        notes=entry.notes,
    )


ANALYZERS = {
    "direct_filled": analyze_direct_filled,
    "lots": analyze_lots,
    "leads": analyze_leads,
    "workflow_instances": analyze_workflow_instances,
    "reservations": lambda db, e, tid: analyze_multi_lot_client(db, e, tid, table="reservations"),
    "contracts": lambda db, e, tid: analyze_multi_lot_client(db, e, tid, table="contracts"),
    "payments": analyze_payments,
    "receipts": analyze_receipts,
    "documents": analyze_documents,
    "via_lead": analyze_via_lead,
    "via_development_fk": analyze_via_development_fk,
    "via_settlement": analyze_via_settlement,
    "settlement_payment_attachments": analyze_settlement_payment_attachments,
    "via_obligation": analyze_via_obligation,
    "obligation_payment_attachments": analyze_obligation_payment_attachments,
    "settlement_verify": analyze_settlement_verify,
    "receivables": analyze_receivables,
    "financial_events": analyze_financial_events,
    "payment_allocations": analyze_payment_allocations,
    "cash_sessions": analyze_cash_sessions,
    "post_sale_services": analyze_post_sale_services,
    "post_sale_charges": analyze_post_sale_charges,
    "post_sale_receipts": analyze_post_sale_receipts,
    "sale_documentation_items": analyze_sale_documentation_items,
    "sale_documentation_attachments": analyze_sale_documentation_attachments,
    "sale_documentation_events": analyze_sale_documentation_events,
    "workflow_transitions": analyze_workflow_transitions,
    "workflow_transition_documents": analyze_workflow_transition_documents,
    "workflow_event_log": analyze_workflow_event_log,
    "approval_requests": analyze_approval_requests,
    "audit_logs": analyze_audit_logs,
    "via_approval_request": analyze_via_approval_request,
    "virtual": analyze_virtual,
    "out_of_scope": analyze_out_of_scope,
}


async def analyze_entry(db: AsyncSession, entry: CatalogEntry, tid: UUID = FGLC_TENANT_ID) -> TableAnalysis:
    fn = ANALYZERS.get(entry.analyzer)
    if fn is None:
        return TableAnalysis(
            table_name=entry.table_name,
            state=ReadinessState.REVIEW_REQUIRED.value,
            risk="medium",
            notes=f"No analyzer for {entry.analyzer}",
            derivation_method=entry.derivation.value,
        )
    return await fn(db, entry, tid)
