"""Lot / sale-allocation invariant checks."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Contract, Lot, Reservation
from app.models.workflow import WorkflowInstance
from app.modules.workflow.definitions.sale_lot_states import (
    SALE_LOT_TERMINAL_STATES,
    SaleLotState,
)
from app.platform.invariants.context import InvariantContext
from app.platform.invariants.exceptions import BusinessInvariantError

_LOCKING_STATES = frozenset(
    {
        SaleLotState.RESERVATION,
        SaleLotState.ENTRADA_RECEBIDA,
        SaleLotState.CONTRACT_SIGNED,
        SaleLotState.PAYMENT_PLAN,
        SaleLotState.IN_PAYMENT,
        SaleLotState.PAID_OFF,
        SaleLotState.LOT_DELIVERED,
        SaleLotState.DOCUMENTATION,
    }
)


async def _get_lot(db: AsyncSession, ctx: InvariantContext) -> Lot:
    if not ctx.lot_id:
        raise BusinessInvariantError(
            'Lote é obrigatório para esta operação',
            code='lot.required',
        )
    lot = await db.get(Lot, ctx.lot_id)
    if not lot or lot.deleted_at is not None:
        raise BusinessInvariantError(
            'Lote não encontrado',
            code='lot.not_found',
            context={'lot_id': str(ctx.lot_id)},
        )
    return lot


async def assert_lot_not_sold_for_new_sale(db: AsyncSession, ctx: InvariantContext) -> None:
    lot = await _get_lot(db, ctx)
    if lot.status == 'sold':
        raise BusinessInvariantError(
            'SALE + LOT ALREADY SOLD: não é possível iniciar venda em lote vendido',
            code='sale.lot_already_sold',
            conflict=True,
            context={'lot_id': str(lot.id), 'status': lot.status},
        )


async def assert_lot_reservable(db: AsyncSession, ctx: InvariantContext) -> None:
    """Reject RESERVATION + LOT ALREADY RESERVED / unavailable."""
    lot = await _get_lot(db, ctx)
    if lot.status not in ('available', 'reserved'):
        raise BusinessInvariantError(
            f'O lote não está disponível para reserva (estado: {lot.status})',
            code='reservation.lot_unavailable',
            conflict=True,
            context={'lot_id': str(lot.id), 'status': lot.status},
        )
    if lot.status == 'sold':
        raise BusinessInvariantError(
            'RESERVATION + LOT ALREADY SOLD',
            code='reservation.lot_sold',
            conflict=True,
            context={'lot_id': str(lot.id)},
        )

    query = select(Reservation).where(
        Reservation.lot_id == lot.id,
        Reservation.status == 'active',
        Reservation.deleted_at.is_(None),
    )
    if ctx.exclude_reservation_id:
        query = query.where(Reservation.id != ctx.exclude_reservation_id)
    existing = (await db.execute(query)).scalar_one_or_none()
    if existing:
        raise BusinessInvariantError(
            'RESERVATION + LOT ALREADY RESERVED: já existe uma reserva activa para este lote',
            code='reservation.lot_already_reserved',
            conflict=True,
            context={
                'lot_id': str(lot.id),
                'reservation_id': str(existing.id),
            },
        )


async def assert_lot_linkable_to_sale(db: AsyncSession, ctx: InvariantContext) -> None:
    """Lot may be linked to at most one non-terminal sale workflow.

    When the *same* workflow already holds the lot (e.g. linked at Qualificado before
    Reserva), that instance must be excluded — otherwise SALE_ADVANCE false-positive
    409 blocks reserve-from-lot for every free lot.
    """
    lot = await _get_lot(db, ctx)
    if ctx.extras.get('current_lot_id') == lot.id:
        return
    if lot.status != 'available':
        raise BusinessInvariantError(
            f'O lote não está disponível para associação (estado: {lot.status})',
            code='sale.lot_not_available',
            context={'lot_id': str(lot.id), 'status': lot.status},
        )
    query = select(WorkflowInstance).where(
        WorkflowInstance.lot_id == lot.id,
        WorkflowInstance.deleted_at.is_(None),
        WorkflowInstance.current_state.notin_(SALE_LOT_TERMINAL_STATES),
    )
    exclude_id = ctx.exclude_workflow_id or ctx.workflow_id
    if exclude_id:
        query = query.where(WorkflowInstance.id != exclude_id)
    other = (await db.execute(query)).scalar_one_or_none()
    if other:
        raise BusinessInvariantError(
            'O lote já está associado a outro fluxo de venda activo',
            code='sale.lot_active_workflow',
            conflict=True,
            context={
                'lot_id': str(lot.id),
                'workflow_id': str(other.id),
                'current_state': other.current_state,
            },
        )


async def assert_no_available_with_active_reservation(
    db: AsyncSession, ctx: InvariantContext
) -> None:
    """Guard before freeing a lot or after mutations that set available."""
    lot = await _get_lot(db, ctx)
    if lot.status != 'available':
        return
    active = (
        await db.execute(
            select(Reservation.id).where(
                Reservation.lot_id == lot.id,
                Reservation.status == 'active',
                Reservation.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if active:
        raise BusinessInvariantError(
            'AVAILABLE LOT + ACTIVE RESERVATION: estado impossível',
            code='lot.available_with_active_reservation',
            conflict=True,
            context={'lot_id': str(lot.id), 'reservation_id': str(active)},
        )


async def assert_no_available_with_active_contract(
    db: AsyncSession, ctx: InvariantContext
) -> None:
    lot = await _get_lot(db, ctx)
    if lot.status != 'available':
        return
    active = (
        await db.execute(
            select(Contract.id).where(
                Contract.lot_id == lot.id,
                Contract.deleted_at.is_(None),
                Contract.status.in_(('draft', 'active', 'signed', 'in_payment')),
            )
        )
    ).scalar_one_or_none()
    if active:
        raise BusinessInvariantError(
            'AVAILABLE LOT + ACTIVE CONTRACT: estado impossível',
            code='lot.available_with_active_contract',
            conflict=True,
            context={'lot_id': str(lot.id), 'contract_id': str(active)},
        )


async def assert_no_available_with_completed_sale(
    db: AsyncSession, ctx: InvariantContext
) -> None:
    lot = await _get_lot(db, ctx)
    if lot.status != 'available':
        return
    completed = (
        await db.execute(
            select(WorkflowInstance.id).where(
                WorkflowInstance.lot_id == lot.id,
                WorkflowInstance.deleted_at.is_(None),
                WorkflowInstance.current_state == SaleLotState.COMPLETED,
            )
        )
    ).scalar_one_or_none()
    if completed:
        raise BusinessInvariantError(
            'AVAILABLE LOT + COMPLETED SALE: estado impossível',
            code='lot.available_with_completed_sale',
            conflict=True,
            context={'lot_id': str(lot.id), 'workflow_id': str(completed)},
        )


async def assert_sold_lot_has_contract(db: AsyncSession, ctx: InvariantContext) -> None:
    lot = await _get_lot(db, ctx)
    if lot.status != 'sold':
        return
    # Only enforce when completing / verifying sold state
    contract = (
        await db.execute(
            select(Contract.id).where(
                Contract.lot_id == lot.id,
                Contract.deleted_at.is_(None),
                Contract.status.notin_(('cancelled',)),
            )
        )
    ).scalar_one_or_none()
    if not contract:
        raise BusinessInvariantError(
            'SOLD LOT + NO CONTRACT: lote vendido sem contrato',
            code='lot.sold_without_contract',
            context={'lot_id': str(lot.id)},
        )


async def assert_sold_lot_has_no_active_reservation(
    db: AsyncSession, ctx: InvariantContext
) -> None:
    lot = await _get_lot(db, ctx)
    if lot.status != 'sold':
        return
    active = (
        await db.execute(
            select(Reservation.id).where(
                Reservation.lot_id == lot.id,
                Reservation.status == 'active',
                Reservation.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if active:
        raise BusinessInvariantError(
            'SOLD LOT + ACTIVE RESERVATION: estado impossível',
            code='lot.sold_with_active_reservation',
            conflict=True,
            context={'lot_id': str(lot.id), 'reservation_id': str(active)},
        )


async def assert_mark_sold_preconditions(db: AsyncSession, ctx: InvariantContext) -> None:
    await assert_sold_lot_has_no_active_reservation(db, ctx)
    # When transitioning TO sold, require contract via extras or existing
    lot = await _get_lot(db, ctx)
    contract_id = ctx.contract_id
    if not contract_id:
        contract_id = (
            await db.execute(
                select(Contract.id).where(
                    Contract.lot_id == lot.id,
                    Contract.deleted_at.is_(None),
                    Contract.status.notin_(('cancelled',)),
                )
            )
        ).scalar_one_or_none()
    if not contract_id:
        raise BusinessInvariantError(
            'SOLD LOT + NO CONTRACT: não é possível marcar lote como vendido sem contrato',
            code='lot.mark_sold_without_contract',
            context={'lot_id': str(lot.id)},
        )
