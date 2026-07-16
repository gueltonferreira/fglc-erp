"""Sale workflow transition invariant checks."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.workflow.definitions.sale_lot_states import (
    SALE_LOT_TERMINAL_STATES,
    SaleLotState,
)
from app.platform.invariants.checks import lots as lot_checks
from app.platform.invariants.context import InvariantContext
from app.platform.invariants.exceptions import BusinessInvariantError


async def assert_sale_start(db: AsyncSession, ctx: InvariantContext) -> None:
    await lot_checks.assert_lot_not_sold_for_new_sale(db, ctx)
    await lot_checks.assert_lot_linkable_to_sale(db, ctx)


async def assert_sale_advance(db: AsyncSession, ctx: InvariantContext) -> None:
    if not ctx.from_state or not ctx.to_state:
        return
    if ctx.from_state in SALE_LOT_TERMINAL_STATES:
        raise BusinessInvariantError(
            'INVALID STATUS TRANSITION: fluxo já terminal',
            code='sale.terminal',
            context={'from_state': ctx.from_state, 'to_state': ctx.to_state},
        )
    if ctx.to_state == SaleLotState.CANCELLED:
        return

    jump_forbidden = {
        (SaleLotState.LEAD, SaleLotState.COMPLETED),
        (SaleLotState.LEAD, SaleLotState.PAID_OFF),
        (SaleLotState.RESERVATION, SaleLotState.COMPLETED),
        (SaleLotState.QUALIFIED, SaleLotState.COMPLETED),
        (SaleLotState.LEAD, SaleLotState.IN_PAYMENT),
    }
    if (ctx.from_state, ctx.to_state) in jump_forbidden:
        raise BusinessInvariantError(
            f'INVALID STATUS TRANSITION: {ctx.from_state} → {ctx.to_state}',
            code='sale.invalid_transition',
            context={'from_state': ctx.from_state, 'to_state': ctx.to_state},
        )

    if ctx.to_state == SaleLotState.RESERVATION and ctx.lot_id:
        # Exclude this workflow — it already holds lot_id after Qualificado link.
        await lot_checks.assert_lot_linkable_to_sale(
            db,
            InvariantContext(
                lot_id=ctx.lot_id,
                workflow_id=ctx.workflow_id,
                exclude_workflow_id=ctx.workflow_id,
                user_id=ctx.user_id,
                from_state=ctx.from_state,
                to_state=ctx.to_state,
            ),
        )

    if ctx.to_state in {
        SaleLotState.PAID_OFF,
        SaleLotState.LOT_DELIVERED,
        SaleLotState.COMPLETED,
        SaleLotState.DOCUMENTATION,
    }:
        if ctx.lot_id:
            await lot_checks.assert_sold_lot_has_no_active_reservation(
                db,
                InvariantContext(lot_id=ctx.lot_id, user_id=ctx.user_id),
            )
