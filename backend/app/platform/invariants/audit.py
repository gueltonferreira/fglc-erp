"""Independent audit trail for invariant violations (survives request rollback)."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from app.core.audit_service import AuditService
from app.core.database import AsyncSessionLocal
from app.platform.invariants.exceptions import BusinessInvariantError
from app.platform.invariants.operations import InvariantOperation

logger = logging.getLogger(__name__)


async def record_invariant_violation(
    *,
    operation: InvariantOperation | str,
    error: BusinessInvariantError,
    user_id: UUID | None,
    context: dict[str, Any] | None = None,
) -> None:
    """Persist violation audit in a dedicated session so rollbacks do not erase it."""
    payload = {
        'operation': str(operation),
        'code': error.code,
        'message': error.message,
        'conflict': error.conflict,
        'context': {**(context or {}), **error.context},
    }
    try:
        async with AsyncSessionLocal() as audit_db:
            await AuditService.log(
                audit_db,
                user_id=user_id,
                action='invariant.violation',
                entity_name='business_invariant',
                entity_id=None,
                new_values=payload,
            )
            await audit_db.commit()
    except Exception:  # noqa: BLE001
        logger.exception(
            'Failed to persist invariant.violation audit for %s (%s)',
            operation,
            error.code,
        )
