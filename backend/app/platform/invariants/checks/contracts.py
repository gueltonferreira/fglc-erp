"""Contract invariant checks."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Client, Contract, Lot
from app.platform.invariants.context import InvariantContext
from app.platform.invariants.exceptions import BusinessInvariantError


async def assert_contract_parties(db: AsyncSession, ctx: InvariantContext) -> None:
    """CONTRACT + LOT/CLIENT MUST EXIST."""
    if ctx.lot_id:
        lot = await db.get(Lot, ctx.lot_id)
        if not lot or lot.deleted_at is not None:
            raise BusinessInvariantError(
                'CONTRACT + LOT DOES NOT EXIST',
                code='contract.lot_not_found',
                context={'lot_id': str(ctx.lot_id)},
            )
    if ctx.client_id:
        client = await db.get(Client, ctx.client_id)
        if not client or client.deleted_at is not None:
            raise BusinessInvariantError(
                'CONTRACT + CLIENT DOES NOT EXIST',
                code='contract.client_not_found',
                context={'client_id': str(ctx.client_id)},
            )


async def assert_contract_create(db: AsyncSession, ctx: InvariantContext) -> None:
    if not ctx.lot_id or not ctx.client_id:
        raise BusinessInvariantError(
            'Contrato requer cliente e lote',
            code='contract.parties_required',
        )
    await assert_contract_parties(db, ctx)
    lot = await db.get(Lot, ctx.lot_id)
    if lot and lot.status == 'sold' and not ctx.extras.get('allow_sold_lot'):
        raise BusinessInvariantError(
            'Não é possível criar contrato para lote já vendido',
            code='contract.lot_already_sold',
            conflict=True,
            context={'lot_id': str(ctx.lot_id)},
        )


async def assert_contract_active_for_payment(
    db: AsyncSession, ctx: InvariantContext
) -> None:
    if not ctx.contract_id:
        raise BusinessInvariantError(
            'Contrato é obrigatório',
            code='contract.required',
        )
    contract = await db.get(Contract, ctx.contract_id)
    if not contract or contract.deleted_at is not None:
        raise BusinessInvariantError(
            'COMPLETED PAYMENT + NO ACTIVE CONTRACT: contrato não encontrado',
            code='contract.not_found',
            context={'contract_id': str(ctx.contract_id)},
        )
    if contract.status in {'cancelled'}:
        raise BusinessInvariantError(
            'COMPLETED PAYMENT + NO ACTIVE CONTRACT: contrato cancelado',
            code='contract.cancelled',
            context={'contract_id': str(contract.id), 'status': contract.status},
        )
