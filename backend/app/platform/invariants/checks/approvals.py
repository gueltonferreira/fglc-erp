"""Approval-engine invariant checks."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.approvals import ApprovalRequest
from app.platform.invariants.context import InvariantContext
from app.platform.invariants.exceptions import BusinessInvariantError

_OPEN = frozenset({'pending', 'escalated', 'awaiting', 'in_review', 'in_progress'})


async def assert_approval_decide(db: AsyncSession, ctx: InvariantContext) -> None:
    if not ctx.approval_request_id:
        raise BusinessInvariantError(
            'Pedido de aprovação é obrigatório',
            code='approval.required',
        )
    request = await db.get(ApprovalRequest, ctx.approval_request_id)
    if not request:
        raise BusinessInvariantError(
            'Pedido de aprovação não encontrado (ORPHAN)',
            code='approval.not_found',
            context={'approval_request_id': str(ctx.approval_request_id)},
        )
    status = str(request.status).lower()
    if status not in _OPEN:
        raise BusinessInvariantError(
            f'INVALID STATUS TRANSITION: aprovação já {status}',
            code='approval.already_decided',
            conflict=True,
            context={
                'approval_request_id': str(request.id),
                'status': status,
            },
        )
