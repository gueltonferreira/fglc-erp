"""Reservation / client / orphan invariant checks."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Client, Lot
from app.platform.invariants.checks import lots as lot_checks
from app.platform.invariants.context import InvariantContext
from app.platform.invariants.exceptions import BusinessInvariantError


async def assert_client_exists(db: AsyncSession, ctx: InvariantContext) -> None:
    if not ctx.client_id:
        raise BusinessInvariantError(
            'Cliente é obrigatório',
            code='client.required',
        )
    client = await db.get(Client, ctx.client_id)
    if not client or client.deleted_at is not None:
        raise BusinessInvariantError(
            'PAYMENT/CONTRACT + CLIENT DOES NOT EXIST: cliente não encontrado',
            code='client.not_found',
            context={'client_id': str(ctx.client_id)},
        )


async def assert_reservation_create(db: AsyncSession, ctx: InvariantContext) -> None:
    await assert_client_exists(db, ctx)
    await lot_checks.assert_lot_reservable(db, ctx)
    lot = await db.get(Lot, ctx.lot_id)
    if lot and lot.status == 'sold':
        raise BusinessInvariantError(
            'RESERVATION + LOT ALREADY SOLD',
            code='reservation.lot_sold',
            conflict=True,
        )


async def assert_reservation_cancel(db: AsyncSession, ctx: InvariantContext) -> None:
    if not ctx.reservation_id and not ctx.lot_id:
        raise BusinessInvariantError(
            'Reserva é obrigatória para cancelamento',
            code='reservation.required',
        )
