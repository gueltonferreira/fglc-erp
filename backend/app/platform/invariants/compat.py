"""Bridge BusinessInvariantError → existing WorkflowError types."""

from __future__ import annotations

from app.modules.workflow.domain.exceptions import (
    WorkflowConflictError,
    WorkflowRuleViolationError,
)
from app.platform.invariants.exceptions import BusinessInvariantError


def raise_as_workflow(exc: BusinessInvariantError) -> None:
    """Re-raise so legacy routers catching WorkflowError keep working."""
    if exc.conflict:
        raise WorkflowConflictError(str(exc)) from exc
    raise WorkflowRuleViolationError(str(exc)) from exc


async def run_or_workflow(coro):
    """Await invariant coroutine; map BusinessInvariantError to WorkflowError."""
    try:
        return await coro
    except BusinessInvariantError as exc:
        raise_as_workflow(exc)
