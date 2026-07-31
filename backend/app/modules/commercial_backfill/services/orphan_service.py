"""Phase 3.2A — orphan classification (read-only, no tenant_id writes).

Classifies every commercial-backfill orphan into A–L and proposes a strategy
without applying any resolution.
"""

from __future__ import annotations

import csv
import datetime
import hashlib
import io
import json
import uuid
from copy import deepcopy
from threading import Lock
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import tenant_flags
from app.models.tenant import FGLC_TENANT_ID
from app.modules.commercial_backfill.checksums import integrity_report
from app.modules.commercial_backfill.orphan_taxonomy import (
    ALLOWED_CATEGORIES,
    CATEGORY_LABELS,
    EXPECTED_ORPHAN_TOTAL,
    ORPHAN_MIGRATION_NAME,
    PHASE,
    OrphanCategory,
    OrphanState,
    ResolutionStrategy,
)
from app.modules.commercial_backfill.services.backfill_service import CommercialBackfillService

_lock = Lock()
_reports: list[dict[str, Any]] = []
_MAX = 10


def _store(report: dict) -> None:
    with _lock:
        _reports.append(deepcopy(report))
        while len(_reports) > _MAX:
            _reports.pop(0)


def latest_orphan_report() -> dict | None:
    with _lock:
        return deepcopy(_reports[-1]) if _reports else None


def previous_orphan_report() -> dict | None:
    with _lock:
        return deepcopy(_reports[-2]) if len(_reports) >= 2 else None


def clear_orphan_reports() -> None:
    with _lock:
        _reports.clear()


def _sha(payload: object) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode()).hexdigest()


class OrphanResolutionService:
    """Read-only orphan inventory + classification for Phase 3.2A."""

    @classmethod
    async def classify(
        cls,
        db: AsyncSession,
        *,
        correlation_id: str | None = None,
        table_filter: str | None = None,
        category_filter: str | None = None,
        state_filter: str | None = None,
        tenant_id: UUID | None = None,
    ) -> dict[str, Any]:
        tid = tenant_id or FGLC_TENANT_ID
        corr = correlation_id or str(uuid.uuid4())
        nested = await db.begin_nested()
        try:
            # Re-run commercial dry-run for baseline reproducibility
            dry = await CommercialBackfillService.dry_run(db, correlation_id=f"{corr}-dry")
            integrity = await integrity_report(db, tenant_id=tid)

            orphans: list[dict] = []
            orphans.extend(await cls._classify_leads(db, tid))
            orphans.extend(await cls._classify_workflows(db, tid))
            orphans.extend(await cls._classify_agenda(db, tid))
            orphans.extend(await cls._classify_reminders(db, tid))
            orphans.extend(await cls._classify_audit(db, tid))

            if table_filter:
                orphans = [o for o in orphans if o["table_name"] == table_filter]
            if category_filter:
                orphans = [o for o in orphans if o["category"] == category_filter]
            if state_filter:
                orphans = [o for o in orphans if o["state"] == state_filter]

            # Validate every row has a legal category
            unclassified = [o for o in orphans if o["category"] not in ALLOWED_CATEGORIES]
            for o in orphans:
                if o["category"] not in ALLOWED_CATEGORIES:
                    o["category"] = OrphanCategory.J_HUMAN_REVIEW.value
                    o["strategy"] = ResolutionStrategy.BLOCKER.value
                    o["state"] = OrphanState.BLOCKED.value

            summary = cls._summarize(orphans, dry=dry)
            decision = cls._decision(summary, dry=dry, integrity=integrity)

            orphan_ids = sorted(f"{o['table_name']}:{o['record_id']}" for o in orphans)
            category_hist = {}
            strategy_hist = {}
            for o in orphans:
                category_hist[o["category"]] = category_hist.get(o["category"], 0) + 1
                strategy_hist[o["strategy"]] = strategy_hist.get(o["strategy"], 0) + 1

            checksums = {
                "orphan_set": _sha(orphan_ids),
                "categories": _sha(category_hist),
                "decisions": _sha(
                    sorted(
                        (
                            o["table_name"],
                            o["record_id"],
                            o["category"],
                            o["strategy"],
                            o["state"],
                        )
                        for o in orphans
                    )
                ),
                "manual_mapping_export": _sha(cls._manual_rows(orphans)),
                "data_repair_plan": _sha(cls._repair_rows(orphans)),
                "phase32_global": dry.get("global_checksum"),
                "integrity": integrity.get("checksum_before"),
            }

            report = {
                "ok": summary["unclassified"] == 0 and summary["blockers"] == 0,
                "phase": PHASE,
                "migration_name": ORPHAN_MIGRATION_NAME,
                "mode": "classify_only",
                "persisted": False,
                "backfill_executed": False,
                "resolution_applied": False,
                "apply_blocked": True,
                "correlation_id": corr,
                "tenant_id": str(tid),
                "tenant_enforcement": tenant_flags.enforcement_mode(),
                "expected_orphan_total": EXPECTED_ORPHAN_TOTAL,
                "phase32_baseline": {
                    "total_records": dry.get("summary", {}).get("total_records"),
                    "total_to_fill": dry.get("summary", {}).get("total_to_fill"),
                    "total_orphans": dry.get("summary", {}).get("total_orphans"),
                    "total_conflicts": dry.get("summary", {}).get("total_conflicts"),
                    "global_checksum": dry.get("global_checksum"),
                    "decision": dry.get("decision"),
                },
                "integrity": {
                    "financial_integrity": integrity.get("financial_integrity"),
                    "numberings_integrity": integrity.get("numberings_integrity"),
                    "checksums_match": integrity.get("checksums_match"),
                    "checksum_before": integrity.get("checksum_before"),
                    "checksum_projected": integrity.get("checksum_projected"),
                },
                "category_labels": CATEGORY_LABELS,
                "orphans": orphans,
                "tables": cls._by_table(orphans),
                "summary": summary,
                "checksums": checksums,
                "manual_mapping": cls._manual_rows(orphans),
                "data_repair_plan": cls._repair_rows(orphans),
                "alternative_rules": cls._documented_rules(),
                "decision": decision,
                "generated_at": datetime.datetime.now(datetime.UTC).isoformat(),
            }
            if not table_filter and not category_filter and not state_filter:
                _store(report)
            return report
        finally:
            await nested.rollback()

    @classmethod
    async def classify_and_cache(cls, db: AsyncSession, **kwargs) -> dict:
        """Always produce full report and cache it."""
        kwargs.pop("table_filter", None)
        kwargs.pop("category_filter", None)
        kwargs.pop("state_filter", None)
        return await cls.classify(db, **kwargs)

    @classmethod
    def _documented_rules(cls) -> list[dict]:
        return [
            {
                "id": "alt_lead_via_owner",
                "tables": ["leads"],
                "rule": "users.tenant_id via leads.owner_id",
                "unequivocal": True,
            },
            {
                "id": "alt_workflow_via_owner",
                "tables": ["workflow_instances"],
                "rule": "users.tenant_id via owner_id (must equal started_by.tenant_id)",
                "unequivocal": True,
            },
            {
                "id": "alt_agenda_via_assignee_or_lead_owner",
                "tables": ["commercial_agenda_events"],
                "rule": "assigned_to.tenant_id == lead.owner.tenant_id",
                "unequivocal": True,
            },
            {
                "id": "alt_reminder_via_user",
                "tables": ["commercial_reminders"],
                "rule": "users.tenant_id via reminders.user_id",
                "unequivocal": True,
            },
            {
                "id": "alt_audit_via_entity",
                "tables": ["audit_logs"],
                "rule": "entity_name+entity_id → commercial tenant path (see matrix)",
                "unequivocal": True,
            },
            {
                "id": "exclude_audit_business_invariant",
                "tables": ["audit_logs"],
                "rule": "entity_name=business_invariant → SAFE_EXCLUSION (technical, no entity_id)",
                "unequivocal": True,
            },
        ]

    @classmethod
    async def _classify_leads(cls, db: AsyncSession, tid: UUID) -> list[dict]:
        rows = (
            await db.execute(
                text(
                    """
                    SELECT ld.id::text AS record_id,
                           u.tenant_id AS owner_tid,
                           ld.status AS meta_status,
                           ld.lead_number AS meta_number
                    FROM leads ld
                    LEFT JOIN developments d ON d.id = ld.development_id
                    LEFT JOIN clients cl ON cl.id = ld.client_id
                    LEFT JOIN users u ON u.id = ld.owner_id
                    WHERE d.id IS NULL AND cl.id IS NULL
                    ORDER BY ld.id
                    """
                )
            )
        ).mappings().all()
        out = []
        for r in rows:
            owner_tid = r["owner_tid"]
            if owner_tid is None:
                cat, strat, state = (
                    OrphanCategory.A_PARENT_ABSENT.value,
                    ResolutionStrategy.MANUAL_MAPPING_REQUIRED.value,
                    OrphanState.MANUAL_REVIEW.value,
                )
                alt = None
                risk = "high"
            elif owner_tid != tid:
                cat, strat, state = (
                    OrphanCategory.J_HUMAN_REVIEW.value,
                    ResolutionStrategy.BLOCKER.value,
                    OrphanState.BLOCKED.value,
                )
                alt = str(owner_tid)
                risk = "critical"
            else:
                cat, strat, state = (
                    OrphanCategory.I_ALT_DERIVATION.value,
                    ResolutionStrategy.AUTO_RESOLVABLE.value,
                    OrphanState.READY.value,
                )
                alt = str(tid)
                risk = "low"
            out.append(
                cls._row(
                    table="leads",
                    record_id=r["record_id"],
                    category=cat,
                    cause="development_id and client_id both NULL; primary join path unavailable",
                    missing="developments / clients",
                    alt_rule="via leads.owner_id → users.tenant_id",
                    proposed_tenant=alt,
                    strategy=strat,
                    state=state,
                    risk=risk,
                    future_action="Future apply: set tenant_id from owner when strategy=AUTO_RESOLVABLE",
                    evidence={"status": r["meta_status"], "lead_number": r["meta_number"]},
                )
            )
        return out

    @classmethod
    async def _classify_workflows(cls, db: AsyncSession, tid: UUID) -> list[dict]:
        rows = (
            await db.execute(
                text(
                    """
                    SELECT w.id::text AS record_id,
                           w.reference_number,
                           w.current_state,
                           w.lead_id IS NOT NULL AS has_lead,
                           ld.id IS NOT NULL AS lead_exists,
                           ou.tenant_id AS owner_tid,
                           su.tenant_id AS starter_tid
                    FROM workflow_instances w
                    LEFT JOIN developments d ON d.id = w.development_id
                    LEFT JOIN lots l ON l.id = w.lot_id
                    LEFT JOIN clients cl ON cl.id = w.client_id
                    LEFT JOIN leads ld ON ld.id = w.lead_id
                    LEFT JOIN users ou ON ou.id = w.owner_id
                    LEFT JOIN users su ON su.id = w.started_by_id
                    WHERE d.id IS NULL AND l.id IS NULL AND cl.id IS NULL
                    ORDER BY w.id
                    """
                )
            )
        ).mappings().all()
        out = []
        for r in rows:
            owner_tid, starter_tid = r["owner_tid"], r["starter_tid"]
            historical = not r["has_lead"] or not r["lead_exists"]
            if owner_tid is None or starter_tid is None:
                cat, strat, state, risk = (
                    OrphanCategory.A_PARENT_ABSENT.value,
                    ResolutionStrategy.MANUAL_MAPPING_REQUIRED.value,
                    OrphanState.MANUAL_REVIEW.value,
                    "high",
                )
                proposed = None
            elif owner_tid != starter_tid:
                cat, strat, state, risk = (
                    OrphanCategory.J_HUMAN_REVIEW.value,
                    ResolutionStrategy.BLOCKER.value,
                    OrphanState.BLOCKED.value,
                    "critical",
                )
                proposed = None
            elif owner_tid != tid:
                cat, strat, state, risk = (
                    OrphanCategory.J_HUMAN_REVIEW.value,
                    ResolutionStrategy.BLOCKER.value,
                    OrphanState.BLOCKED.value,
                    "critical",
                )
                proposed = str(owner_tid)
            else:
                cat = (
                    OrphanCategory.C_HISTORICAL_NO_PARENT.value
                    if historical
                    else OrphanCategory.I_ALT_DERIVATION.value
                )
                strat, state, risk = (
                    ResolutionStrategy.AUTO_RESOLVABLE.value,
                    OrphanState.READY.value,
                    "low",
                )
                proposed = str(tid)
            out.append(
                cls._row(
                    table="workflow_instances",
                    record_id=r["record_id"],
                    category=cat,
                    cause=(
                        "no development/lot/client; "
                        + (
                            "subject lead missing (historical cancelled)"
                            if historical
                            else "linked lead also lacks development/client"
                        )
                    ),
                    missing="developments / lots / clients (+ lead parent path)",
                    alt_rule="via owner_id → users.tenant_id (= started_by.tenant_id)",
                    proposed_tenant=proposed,
                    strategy=strat,
                    state=state,
                    risk=risk,
                    future_action="Future apply: set tenant_id from owner when AUTO_RESOLVABLE",
                    evidence={
                        "reference_number": r["reference_number"],
                        "current_state": r["current_state"],
                        "historical_no_lead": historical,
                    },
                )
            )
        return out

    @classmethod
    async def _classify_agenda(cls, db: AsyncSession, tid: UUID) -> list[dict]:
        rows = (
            await db.execute(
                text(
                    """
                    SELECT e.id::text AS record_id,
                           e.event_type,
                           u.tenant_id AS assignee_tid,
                           ou.tenant_id AS lead_owner_tid
                    FROM commercial_agenda_events e
                    LEFT JOIN leads ld ON ld.id = e.lead_id
                    LEFT JOIN developments d ON d.id = ld.development_id
                    LEFT JOIN clients cl ON cl.id = ld.client_id
                    LEFT JOIN users u ON u.id = e.assigned_to_id
                    LEFT JOIN users ou ON ou.id = ld.owner_id
                    WHERE ld.id IS NULL OR (d.id IS NULL AND cl.id IS NULL)
                    ORDER BY e.id
                    """
                )
            )
        ).mappings().all()
        out = []
        for r in rows:
            a, b = r["assignee_tid"], r["lead_owner_tid"]
            if a is None or b is None:
                cat, strat, state, risk, proposed = (
                    OrphanCategory.A_PARENT_ABSENT.value,
                    ResolutionStrategy.MANUAL_MAPPING_REQUIRED.value,
                    OrphanState.MANUAL_REVIEW.value,
                    "high",
                    None,
                )
            elif a != b:
                cat, strat, state, risk, proposed = (
                    OrphanCategory.J_HUMAN_REVIEW.value,
                    ResolutionStrategy.BLOCKER.value,
                    OrphanState.BLOCKED.value,
                    "critical",
                    None,
                )
            elif a != tid:
                cat, strat, state, risk, proposed = (
                    OrphanCategory.J_HUMAN_REVIEW.value,
                    ResolutionStrategy.BLOCKER.value,
                    OrphanState.BLOCKED.value,
                    "critical",
                    str(a),
                )
            else:
                cat, strat, state, risk, proposed = (
                    OrphanCategory.I_ALT_DERIVATION.value,
                    ResolutionStrategy.AUTO_RESOLVABLE.value,
                    OrphanState.READY.value,
                    "low",
                    str(tid),
                )
            out.append(
                cls._row(
                    table="commercial_agenda_events",
                    record_id=r["record_id"],
                    category=cat,
                    cause="lead lacks development/client tenant path",
                    missing="lead → development/client",
                    alt_rule="assigned_to.tenant_id == lead.owner.tenant_id",
                    proposed_tenant=proposed,
                    strategy=strat,
                    state=state,
                    risk=risk,
                    future_action="Future apply: set tenant_id from assignee when AUTO_RESOLVABLE",
                    evidence={"event_type": r["event_type"]},
                )
            )
        return out

    @classmethod
    async def _classify_reminders(cls, db: AsyncSession, tid: UUID) -> list[dict]:
        rows = (
            await db.execute(
                text(
                    """
                    SELECT rem.id::text AS record_id,
                           u.tenant_id AS user_tid
                    FROM commercial_reminders rem
                    LEFT JOIN leads ld ON ld.id = rem.lead_id
                    LEFT JOIN developments d ON d.id = ld.development_id
                    LEFT JOIN clients cl ON cl.id = ld.client_id
                    LEFT JOIN users u ON u.id = rem.user_id
                    WHERE ld.id IS NULL OR (d.id IS NULL AND cl.id IS NULL)
                    ORDER BY rem.id
                    """
                )
            )
        ).mappings().all()
        out = []
        for r in rows:
            ut = r["user_tid"]
            if ut is None:
                cat, strat, state, risk, proposed = (
                    OrphanCategory.A_PARENT_ABSENT.value,
                    ResolutionStrategy.MANUAL_MAPPING_REQUIRED.value,
                    OrphanState.MANUAL_REVIEW.value,
                    "high",
                    None,
                )
            elif ut != tid:
                cat, strat, state, risk, proposed = (
                    OrphanCategory.J_HUMAN_REVIEW.value,
                    ResolutionStrategy.BLOCKER.value,
                    OrphanState.BLOCKED.value,
                    "critical",
                    str(ut),
                )
            else:
                cat, strat, state, risk, proposed = (
                    OrphanCategory.I_ALT_DERIVATION.value,
                    ResolutionStrategy.AUTO_RESOLVABLE.value,
                    OrphanState.READY.value,
                    "low",
                    str(tid),
                )
            out.append(
                cls._row(
                    table="commercial_reminders",
                    record_id=r["record_id"],
                    category=cat,
                    cause="lead lacks development/client tenant path",
                    missing="lead → development/client",
                    alt_rule="via reminders.user_id → users.tenant_id",
                    proposed_tenant=proposed,
                    strategy=strat,
                    state=state,
                    risk=risk,
                    future_action="Future apply: set tenant_id from user when AUTO_RESOLVABLE",
                    evidence={},
                )
            )
        return out

    @classmethod
    async def _classify_audit(cls, db: AsyncSession, tid: UUID) -> list[dict]:
        rows = (
            await db.execute(
                text(
                    """
                    WITH o AS (
                      SELECT a.id::text AS record_id,
                             a.entity_name,
                             a.entity_id,
                             a.action
                      FROM audit_logs a
                      WHERE a.user_id IS NULL
                    ),
                    resolved AS (
                      SELECT o.*,
                        CASE o.entity_name
                          WHEN 'contract' THEN (
                            SELECT d.tenant_id FROM contracts c
                            JOIN lots l ON l.id = c.lot_id
                            JOIN developments d ON d.id = l.development_id
                            WHERE c.id = o.entity_id)
                          WHEN 'client' THEN (SELECT tenant_id FROM clients WHERE id = o.entity_id)
                          WHEN 'development' THEN (
                            SELECT tenant_id FROM developments WHERE id = o.entity_id)
                          WHEN 'user' THEN (SELECT tenant_id FROM users WHERE id = o.entity_id)
                          WHEN 'lead' THEN (
                            SELECT u.tenant_id FROM leads ld
                            JOIN users u ON u.id = ld.owner_id
                            WHERE ld.id = o.entity_id)
                          WHEN 'reservation' THEN (
                            SELECT d.tenant_id FROM reservations rv
                            JOIN lots l ON l.id = rv.lot_id
                            JOIN developments d ON d.id = l.development_id
                            WHERE rv.id = o.entity_id)
                          WHEN 'approval_request' THEN (
                            SELECT u.tenant_id FROM approval_requests ar
                            JOIN users u ON u.id = ar.requested_by_id
                            WHERE ar.id = o.entity_id)
                          WHEN 'workflow_instance' THEN (
                            SELECT u.tenant_id FROM workflow_instances w
                            JOIN users u ON u.id = w.owner_id
                            WHERE w.id = o.entity_id)
                          WHEN 'settlement_obligation' THEN (
                            SELECT tenant_id FROM settlement_obligations WHERE id = o.entity_id)
                          WHEN 'development_financial_obligation' THEN (
                            SELECT tenant_id FROM development_financial_obligations
                            WHERE id = o.entity_id)
                          ELSE NULL
                        END AS proposed
                      FROM o
                    )
                    SELECT * FROM resolved ORDER BY entity_name, record_id
                    """
                )
            )
        ).mappings().all()
        out = []
        for r in rows:
            ename = r["entity_name"]
            if ename == "business_invariant":
                out.append(
                    cls._row(
                        table="audit_logs",
                        record_id=r["record_id"],
                        category=OrphanCategory.D_TECHNICAL_SYSTEM.value,
                        cause="system invariant log without user_id and without resolvable entity_id",
                        missing="user_id; entity_id null",
                        alt_rule="none — SAFE_EXCLUSION (JSON lot_id incomplete/ambiguous)",
                        proposed_tenant=None,
                        strategy=ResolutionStrategy.SAFE_EXCLUSION.value,
                        state=OrphanState.EXCLUDE.value,
                        risk="low",
                        future_action="Exclude from commercial tenant_id backfill",
                        evidence={"entity_name": ename, "action": r["action"]},
                    )
                )
                continue
            proposed = r["proposed"]
            if proposed is None:
                out.append(
                    cls._row(
                        table="audit_logs",
                        record_id=r["record_id"],
                        category=OrphanCategory.H_POLYMORPHIC_UNRESOLVED.value,
                        cause=f"user_id null; entity_name={ename} not resolved",
                        missing="user_id / entity tenant path",
                        alt_rule=f"entity_name+entity_id ({ename})",
                        proposed_tenant=None,
                        strategy=ResolutionStrategy.MANUAL_MAPPING_REQUIRED.value,
                        state=OrphanState.MANUAL_REVIEW.value,
                        risk="high",
                        future_action="Manual mapping required before apply",
                        evidence={
                            "entity_name": ename,
                            "action": r["action"],
                            "entity_id": str(r["entity_id"]) if r["entity_id"] else None,
                        },
                    )
                )
            elif proposed != tid:
                out.append(
                    cls._row(
                        table="audit_logs",
                        record_id=r["record_id"],
                        category=OrphanCategory.J_HUMAN_REVIEW.value,
                        cause="entity resolves to non-FGLC tenant",
                        missing="user_id",
                        alt_rule=f"entity_name+entity_id ({ename})",
                        proposed_tenant=str(proposed),
                        strategy=ResolutionStrategy.BLOCKER.value,
                        state=OrphanState.BLOCKED.value,
                        risk="critical",
                        future_action="Human review — do not assume FGLC",
                        evidence={"entity_name": ename, "action": r["action"]},
                    )
                )
            else:
                out.append(
                    cls._row(
                        table="audit_logs",
                        record_id=r["record_id"],
                        category=OrphanCategory.I_ALT_DERIVATION.value,
                        cause="user_id null; tenant recovered via entity_name+entity_id",
                        missing="user_id",
                        alt_rule=f"polymorphic entity ({ename}) → tenant",
                        proposed_tenant=str(tid),
                        strategy=ResolutionStrategy.AUTO_RESOLVABLE.value,
                        state=OrphanState.READY.value,
                        risk="low",
                        future_action="Future apply: set tenant_id from entity path",
                        evidence={"entity_name": ename, "action": r["action"]},
                    )
                )
        return out

    @classmethod
    def _row(
        cls,
        *,
        table: str,
        record_id: str,
        category: str,
        cause: str,
        missing: str,
        alt_rule: str,
        proposed_tenant: str | None,
        strategy: str,
        state: str,
        risk: str,
        future_action: str,
        evidence: dict,
    ) -> dict:
        return {
            "table_name": table,
            "record_id": record_id,
            "category": category,
            "category_label": CATEGORY_LABELS.get(category, "UNKNOWN"),
            "technical_cause": cause,
            "missing_relationship": missing,
            "alternative_rule": alt_rule,
            "proposed_tenant_id": proposed_tenant,
            "proposed_decision": strategy,
            "strategy": strategy,
            "state": state,
            "risk": risk,
            "future_action": future_action,
            "evidence_sanitized": evidence,
            "current_relationship": missing,
        }

    @classmethod
    def _by_table(cls, orphans: list[dict]) -> list[dict]:
        buckets: dict[str, list[dict]] = {}
        for o in orphans:
            buckets.setdefault(o["table_name"], []).append(o)
        tables = []
        for name, rows in sorted(buckets.items()):
            strat = {}
            cats = {}
            for r in rows:
                strat[r["strategy"]] = strat.get(r["strategy"], 0) + 1
                cats[r["category"]] = cats.get(r["category"], 0) + 1
            states = {r["state"] for r in rows}
            if OrphanState.BLOCKED.value in states:
                agg_state = OrphanState.BLOCKED.value
            elif OrphanState.DATA_REPAIR.value in states:
                agg_state = OrphanState.DATA_REPAIR.value
            elif OrphanState.MANUAL_REVIEW.value in states:
                agg_state = OrphanState.MANUAL_REVIEW.value
            elif OrphanState.EXCLUDE.value in states and OrphanState.READY.value not in states:
                agg_state = OrphanState.EXCLUDE.value
            else:
                agg_state = OrphanState.READY.value
            tables.append(
                {
                    "table_name": name,
                    "orphan_count": len(rows),
                    "categories": cats,
                    "strategies": strat,
                    "state": agg_state,
                    "sample_ids": [r["record_id"] for r in rows[:5]],
                    "technical_cause": rows[0]["technical_cause"] if rows else "",
                    "alternative_rule": rows[0]["alternative_rule"] if rows else "",
                    "risk": max((r["risk"] for r in rows), key=lambda x: {"low": 0, "medium": 1, "high": 2, "critical": 3}.get(x, 0)),
                }
            )
        return tables

    @classmethod
    def _summarize(cls, orphans: list[dict], *, dry: dict) -> dict:
        def count(strat: str) -> int:
            return sum(1 for o in orphans if o["strategy"] == strat)

        unclassified = sum(1 for o in orphans if o["category"] not in ALLOWED_CATEGORIES)
        return {
            "total_orphans": len(orphans),
            "auto_resolvable": count(ResolutionStrategy.AUTO_RESOLVABLE.value),
            "safe_exclusions": count(ResolutionStrategy.SAFE_EXCLUSION.value),
            "manual_mapping": count(ResolutionStrategy.MANUAL_MAPPING_REQUIRED.value),
            "data_repair": count(ResolutionStrategy.DATA_REPAIR_REQUIRED.value),
            "blockers": count(ResolutionStrategy.BLOCKER.value),
            "unclassified": unclassified,
            "matches_phase32_count": len(orphans) == EXPECTED_ORPHAN_TOTAL
            or dry.get("summary", {}).get("total_orphans") == len(orphans),
            "phase32_orphan_count": dry.get("summary", {}).get("total_orphans"),
            "category_histogram": {
                c: sum(1 for o in orphans if o["category"] == c) for c in sorted(ALLOWED_CATEGORIES)
                if any(o["category"] == c for o in orphans)
            },
        }

    @classmethod
    def _decision(cls, summary: dict, *, dry: dict, integrity: dict) -> str:
        if summary["unclassified"] > 0:
            return "NO-GO"
        if summary["blockers"] > 0:
            return "NO-GO"
        if not integrity.get("checksums_match"):
            return "NO-GO"
        if dry.get("persistence_guard", {}).get("unchanged") is False:
            return "NO-GO"
        if summary["manual_mapping"] > 0 or summary["data_repair"] > 0:
            return "GO_WITH_REVIEW"
        # All classified; auto + safe exclusion only
        return "GO"

    @classmethod
    def _manual_rows(cls, orphans: list[dict]) -> list[dict]:
        rows = []
        for o in orphans:
            if o["strategy"] != ResolutionStrategy.MANUAL_MAPPING_REQUIRED.value:
                continue
            rows.append(
                {
                    "table_name": o["table_name"],
                    "record_id": o["record_id"],
                    "current_relationship": o["current_relationship"],
                    "proposed_tenant_id": o["proposed_tenant_id"],
                    "evidence": o["evidence_sanitized"],
                    "reason": o["technical_cause"],
                    "reviewer": None,
                    "reviewed_at": None,
                    "decision": None,
                    "notes": None,
                    "checksum": _sha(
                        (o["table_name"], o["record_id"], o["category"], o["strategy"])
                    ),
                    "status": "pending",
                }
            )
        return rows

    @classmethod
    def _repair_rows(cls, orphans: list[dict]) -> list[dict]:
        rows = []
        for o in orphans:
            if o["strategy"] != ResolutionStrategy.DATA_REPAIR_REQUIRED.value:
                continue
            rows.append(
                {
                    "table_name": o["table_name"],
                    "record_id": o["record_id"],
                    "expected_parent_table": o["missing_relationship"],
                    "broken_fk": o["missing_relationship"],
                    "proposed_minimal_repair": "Restore valid parent FK only; do not invent relations",
                    "financial_values_change": False,
                    "numberings_change": False,
                    "reversible": True,
                    "requires_business_validation": True,
                    "status": "documented_not_executed",
                }
            )
        return rows

    @classmethod
    def export_manual_mapping_json(cls) -> dict:
        report = latest_orphan_report()
        if not report:
            return {"ok": False, "error": "No orphan report; run classify first"}
        return {
            "ok": True,
            "format": "json",
            "checksum": report["checksums"]["manual_mapping_export"],
            "rows": report.get("manual_mapping", []),
            "count": len(report.get("manual_mapping", [])),
        }

    @classmethod
    def export_manual_mapping_csv(cls) -> str:
        data = cls.export_manual_mapping_json()
        buf = io.StringIO()
        fields = [
            "table_name",
            "record_id",
            "current_relationship",
            "proposed_tenant_id",
            "reason",
            "reviewer",
            "reviewed_at",
            "decision",
            "notes",
            "checksum",
            "status",
        ]
        writer = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in data.get("rows", []):
            writer.writerow(row)
        return buf.getvalue()

    @classmethod
    def get_orphan(cls, table: str, record_id: str) -> dict:
        report = latest_orphan_report()
        if not report:
            return {"ok": False, "error": "No orphan report"}
        for o in report.get("orphans", []):
            if o["table_name"] == table and o["record_id"] == record_id:
                return {"ok": True, "orphan": o}
        return {"ok": False, "error": "Not found"}

    @classmethod
    def list_from_cache(
        cls,
        *,
        table: str | None = None,
        category: str | None = None,
        state: str | None = None,
    ) -> dict:
        report = latest_orphan_report()
        if not report:
            return {"ok": False, "error": "No orphan report; POST/GET classify first"}
        orphans = report["orphans"]
        if table:
            orphans = [o for o in orphans if o["table_name"] == table]
        if category:
            orphans = [o for o in orphans if o["category"] == category]
        if state:
            orphans = [o for o in orphans if o["state"] == state]
        return {
            "ok": True,
            "correlation_id": report.get("correlation_id"),
            "count": len(orphans),
            "orphans": orphans,
            "summary": report.get("summary"),
            "decision": report.get("decision"),
        }

    @classmethod
    def diff(cls) -> dict:
        a, b = previous_orphan_report(), latest_orphan_report()
        if not a or not b:
            return {"comparable": False, "reason": "Need two classification runs"}
        return {
            "comparable": True,
            "left_correlation_id": a.get("correlation_id"),
            "right_correlation_id": b.get("correlation_id"),
            "checksum_match": a.get("checksums") == b.get("checksums"),
            "orphan_set_match": a["checksums"]["orphan_set"] == b["checksums"]["orphan_set"],
            "categories_match": a["checksums"]["categories"] == b["checksums"]["categories"],
            "decisions_match": a["checksums"]["decisions"] == b["checksums"]["decisions"],
            "summary_left": a.get("summary"),
            "summary_right": b.get("summary"),
        }

    @classmethod
    async def validate(cls, db: AsyncSession, *, correlation_id: str | None = None) -> dict:
        report = await cls.classify_and_cache(db, correlation_id=correlation_id)
        return {
            "ok": report["summary"]["unclassified"] == 0 and report["summary"]["blockers"] == 0,
            "decision": report["decision"],
            "summary": report["summary"],
            "checksums": report["checksums"],
            "persisted": False,
            "resolution_applied": False,
            "apply_blocked": True,
            "all_classified": report["summary"]["unclassified"] == 0,
            "tenant_enforcement": report["tenant_enforcement"],
        }
