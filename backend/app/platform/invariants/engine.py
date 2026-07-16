"""Central Business Invariants engine."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.platform.invariants.audit import record_invariant_violation
from app.platform.invariants.context import InvariantContext
from app.platform.invariants.exceptions import BusinessInvariantError
from app.platform.invariants.operations import InvariantOperation
from app.platform.invariants.registry import checks_for

logger = logging.getLogger(__name__)


class InvariantEngine:
    """Run registered checks before a critical transaction mutates state."""

    @staticmethod
    async def assert_operation(
        db: AsyncSession,
        operation: InvariantOperation | str,
        ctx: InvariantContext | None = None,
        *,
        user_id: UUID | None = None,
        **kwargs: Any,
    ) -> None:
        """Validate ``operation``. On failure: audit (separate commit) then raise.

        The caller's ``db`` session is left unchanged — no business rows written.
        """
        op = InvariantOperation(operation) if not isinstance(operation, InvariantOperation) else operation
        context = ctx or InvariantContext()
        if user_id is not None:
            context.user_id = user_id
        for key, value in kwargs.items():
            if hasattr(context, key) and value is not None:
                setattr(context, key, value)
            elif value is not None:
                context.extras[key] = value

        checks = checks_for(op)
        if not checks:
            logger.debug('No invariant checks registered for %s', op)
            return

        try:
            for check in checks:
                await check(db, context)
        except BusinessInvariantError as exc:
            await record_invariant_violation(
                operation=op,
                error=exc,
                user_id=context.user_id,
                context=context.snapshot(),
            )
            # Ensure caller's unit of work has no dirty business state from checks
            # (checks are read-only; still expire nothing).
            raise
