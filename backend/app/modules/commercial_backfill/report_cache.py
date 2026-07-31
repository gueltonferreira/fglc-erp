"""In-process report cache for dry-run results (Phase 3.2).

Intentionally does **not** write to the database — dry-run must leave zero
persisted side effects.
"""

from __future__ import annotations

from copy import deepcopy
from threading import Lock
from typing import Any

_lock = Lock()
_reports: list[dict[str, Any]] = []
_MAX = 10


def store_report(report: dict[str, Any]) -> None:
    with _lock:
        _reports.append(deepcopy(report))
        while len(_reports) > _MAX:
            _reports.pop(0)


def latest_report() -> dict[str, Any] | None:
    with _lock:
        return deepcopy(_reports[-1]) if _reports else None


def previous_report() -> dict[str, Any] | None:
    with _lock:
        return deepcopy(_reports[-2]) if len(_reports) >= 2 else None


def clear_reports() -> None:
    with _lock:
        _reports.clear()


def diff_reports(a: dict[str, Any] | None, b: dict[str, Any] | None) -> dict[str, Any]:
    if a is None or b is None:
        return {
            "comparable": False,
            "reason": "Need at least two dry-run reports in this process",
            "left": bool(a),
            "right": bool(b),
        }
    left_tables = {t["table_name"]: t for t in a.get("tables", [])}
    right_tables = {t["table_name"]: t for t in b.get("tables", [])}
    keys = sorted(set(left_tables) | set(right_tables))
    deltas = []
    for k in keys:
        lt = left_tables.get(k, {})
        rt = right_tables.get(k, {})
        fields = (
            "total_records",
            "to_fill",
            "fglc_proposed",
            "orphans",
            "conflicts",
            "ambiguities",
            "checksum_before",
            "state",
        )
        changed = {f: {"left": lt.get(f), "right": rt.get(f)} for f in fields if lt.get(f) != rt.get(f)}
        if changed:
            deltas.append({"table": k, "changed": changed})
    return {
        "comparable": True,
        "left_correlation_id": a.get("correlation_id"),
        "right_correlation_id": b.get("correlation_id"),
        "left_global_checksum": a.get("global_checksum"),
        "right_global_checksum": b.get("global_checksum"),
        "global_checksum_match": a.get("global_checksum") == b.get("global_checksum"),
        "table_deltas": deltas,
        "summary_left": a.get("summary"),
        "summary_right": b.get("summary"),
    }
