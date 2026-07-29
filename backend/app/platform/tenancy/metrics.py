"""In-process tenant resolution metrics (no external dependency)."""

from __future__ import annotations

import threading
from collections import Counter

_lock = threading.Lock()
_counters: Counter[str] = Counter()


def increment(metric: str, *, amount: int = 1) -> None:
    with _lock:
        _counters[metric] += amount


def snapshot() -> dict[str, int]:
    with _lock:
        return dict(_counters)


def reset() -> None:
    with _lock:
        _counters.clear()


# Canonical metric names
RESOLUTION_SUCCESS = 'tenant_resolution_success'
RESOLUTION_FALLBACK = 'tenant_resolution_fallback'
RESOLUTION_CONFLICT = 'tenant_resolution_conflict'
TENANT_MISSING = 'tenant_missing'
TENANT_SUSPENDED = 'tenant_suspended'
SCOPE_VIOLATION = 'tenant_scope_violation'
