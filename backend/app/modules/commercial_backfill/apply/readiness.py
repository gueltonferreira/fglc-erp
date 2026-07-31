"""Readiness gate — all Phase 3.3 apply components are READINESS ONLY."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.core import tenant_flags
from app.modules.commercial_backfill.apply.constants import (
    APPLY_STILL_BLOCKED_DETAIL,
    PHASE_APPLY_PREP,
    READINESS_ONLY,
)


class ApplyNotAllowedError(RuntimeError):
    """Raised when any component attempts a real write path."""


@dataclass(frozen=True, slots=True)
class ReadinessContext:
    phase: str = PHASE_APPLY_PREP
    readiness_only: bool = True
    allow_apply: bool = False
    mode: str = "readiness_only"
    detail: str = APPLY_STILL_BLOCKED_DETAIL

    def to_dict(self) -> dict[str, Any]:
        return {
            "phase": self.phase,
            "readiness_only": self.readiness_only,
            "allow_apply": self.allow_apply,
            "mode": self.mode,
            "detail": self.detail,
            "tenant_enforcement": tenant_flags.enforcement_mode(),
            "commercial_backfill_mode": tenant_flags.commercial_backfill_mode(),
            "batch_size": tenant_flags.commercial_backfill_batch_size(),
        }


def readiness_context() -> ReadinessContext:
    # Hard gate: Phase 3.3 never enables apply even if env claims otherwise.
    return ReadinessContext(
        readiness_only=READINESS_ONLY,
        allow_apply=False,
        mode="readiness_only",
    )


def assert_readiness_only(*, operation: str) -> None:
    """Every mutating-looking entrypoint must call this before any DB write plan."""
    ctx = readiness_context()
    if ctx.readiness_only or not ctx.allow_apply or not tenant_flags.commercial_backfill_allow_apply():
        # In Phase 3.3 this always raises for execute paths; planning paths call
        # assert_planning_allowed instead.
        raise ApplyNotAllowedError(
            f"Operation '{operation}' blocked: {APPLY_STILL_BLOCKED_DETAIL}"
        )


def assert_planning_allowed(*, operation: str) -> ReadinessContext:
    """Planning / simulate / validate are allowed; still readiness-only."""
    ctx = readiness_context()
    if not tenant_flags.commercial_backfill_enabled():
        raise ApplyNotAllowedError(f"Operation '{operation}' unavailable: commercial backfill disabled")
    return ctx
