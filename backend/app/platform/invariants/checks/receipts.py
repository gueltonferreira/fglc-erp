"""Receipt invariant checks."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Payment, Receipt
from app.platform.invariants.context import InvariantContext
from app.platform.invariants.exceptions import BusinessInvariantError


async def assert_receipt_issue(db: AsyncSession, ctx: InvariantContext) -> None:
    if not ctx.payment_id:
        raise BusinessInvariantError(
            'RECEIPT + PAYMENT DOES NOT EXIST: pagamento obrigatório',
            code='receipt.payment_required',
        )
    payment = await db.get(Payment, ctx.payment_id)
    if not payment or payment.deleted_at is not None:
        raise BusinessInvariantError(
            'RECEIPT + PAYMENT DOES NOT EXIST',
            code='receipt.payment_not_found',
            context={'payment_id': str(ctx.payment_id)},
        )


async def assert_receipt_cancel(db: AsyncSession, ctx: InvariantContext) -> None:
    if not ctx.receipt_id:
        raise BusinessInvariantError(
            'Recibo é obrigatório',
            code='receipt.required',
        )
    receipt = await db.get(Receipt, ctx.receipt_id)
    if not receipt or receipt.deleted_at is not None:
        raise BusinessInvariantError(
            'Recibo não encontrado (ORPHAN / missing)',
            code='receipt.not_found',
            context={'receipt_id': str(ctx.receipt_id)},
        )
    if receipt.status == 'cancelled':
        raise BusinessInvariantError(
            'Recibo já está cancelado',
            code='receipt.already_cancelled',
            context={'receipt_id': str(receipt.id)},
        )
    if receipt.payment_id:
        payment = await db.get(Payment, receipt.payment_id)
        if not payment or payment.deleted_at is not None:
            raise BusinessInvariantError(
                'RECEIPT + PAYMENT DOES NOT EXIST (orphan receipt)',
                code='receipt.orphan_payment',
                context={
                    'receipt_id': str(receipt.id),
                    'payment_id': str(receipt.payment_id),
                },
            )
