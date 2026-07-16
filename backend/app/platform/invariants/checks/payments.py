"""Payment / finance amount invariant checks."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.real_estate import Client, Contract, Payment
from app.modules.finance.services.calculator import FinanceCalculator
from app.platform.invariants.checks import contracts as contract_checks
from app.platform.invariants.context import InvariantContext
from app.platform.invariants.exceptions import BusinessInvariantError


async def assert_payment_exists(db: AsyncSession, ctx: InvariantContext) -> Payment:
    if not ctx.payment_id:
        raise BusinessInvariantError(
            'Pagamento/prestação é obrigatório',
            code='payment.required',
        )
    payment = (
        await db.execute(
            select(Payment)
            .options(selectinload(Payment.contract))
            .where(Payment.id == ctx.payment_id, Payment.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if not payment:
        raise BusinessInvariantError(
            'RECEIPT + PAYMENT DOES NOT EXIST' if ctx.extras.get('for_receipt') else 'Prestação não encontrada',
            code='payment.not_found',
            context={'payment_id': str(ctx.payment_id)},
        )
    return payment


async def assert_no_negative_amounts(db: AsyncSession, ctx: InvariantContext) -> None:
    if ctx.amount is not None and ctx.amount < 0:
        raise BusinessInvariantError(
            'NEGATIVE BALANCE / NEGATIVE INSTALLMENT: valor não pode ser negativo',
            code='finance.negative_amount',
            context={'amount': str(ctx.amount)},
        )
    payment = None
    if ctx.payment_id:
        payment = await db.get(Payment, ctx.payment_id)
    if payment:
        for field in ('amount_due', 'amount_paid', 'original_amount'):
            value = getattr(payment, field, None)
            if value is not None and Decimal(str(value)) < 0:
                raise BusinessInvariantError(
                    f'NEGATIVE INSTALLMENT: {field} negativo',
                    code='finance.negative_installment',
                    context={'payment_id': str(payment.id), 'field': field},
                )


async def assert_payment_register(db: AsyncSession, ctx: InvariantContext) -> None:
    await assert_no_negative_amounts(db, ctx)
    if ctx.amount is not None and ctx.amount <= 0:
        raise BusinessInvariantError(
            'Valor pago deve ser maior que zero',
            code='payment.amount_must_be_positive',
            context={'amount': str(ctx.amount)},
        )

    payment = await assert_payment_exists(db, ctx)
    ctx.contract_id = ctx.contract_id or payment.contract_id
    await contract_checks.assert_contract_active_for_payment(db, ctx)

    contract = await db.get(Contract, payment.contract_id)
    if not contract:
        raise BusinessInvariantError(
            'COMPLETED PAYMENT + NO ACTIVE CONTRACT',
            code='payment.contract_missing',
            context={'payment_id': str(payment.id)},
        )
    if contract.client_id:
        client = await db.get(Client, contract.client_id)
        if not client or client.deleted_at is not None:
            raise BusinessInvariantError(
                'PAYMENT + CLIENT DOES NOT EXIST',
                code='payment.client_not_found',
                context={'client_id': str(contract.client_id)},
            )

    if payment.status in {'paid', 'cancelled', 'refunded'}:
        raise BusinessInvariantError(
            'Prestação já está paga'
            if payment.status == 'paid'
            else 'Prestação não aceita pagamentos neste estado',
            code='payment.invalid_status',
            context={'payment_id': str(payment.id), 'status': payment.status},
        )

    if ctx.amount is not None:
        allow_over = bool(ctx.extras.get('allow_overpayment'))
        owed = FinanceCalculator.amount_owed(payment)
        if ctx.amount > owed and not allow_over:
            raise BusinessInvariantError(
                'Valor excede o saldo em dívida — confirme pagamento a maior',
                code='payment.exceeds_balance',
                context={
                    'amount': str(ctx.amount),
                    'owed': str(owed),
                    'payment_id': str(payment.id),
                },
            )

        # PAYMENT + TOTAL GREATER THAN CONTRACT VALUE (cumulative)
        total_value = Decimal(str(contract.total_amount or 0))
        already = sum(
            (
                Decimal(str(p.amount_paid or 0))
                for p in (
                    await db.execute(
                        select(Payment).where(
                            Payment.contract_id == contract.id,
                            Payment.deleted_at.is_(None),
                        )
                    )
                ).scalars().all()
            ),
            Decimal('0'),
        )
        projected = already + ctx.amount
        # Allow small tolerance for rounding; block only clear over-contract
        if total_value > 0 and projected > total_value + Decimal('0.05') and not allow_over:
            raise BusinessInvariantError(
                'PAYMENT + TOTAL GREATER THAN CONTRACT VALUE',
                code='payment.exceeds_contract_value',
                context={
                    'projected': str(projected),
                    'contract_value': str(total_value),
                    'contract_id': str(contract.id),
                },
            )


async def assert_payment_reverse(db: AsyncSession, ctx: InvariantContext) -> None:
    payment = await assert_payment_exists(db, ctx)
    if payment.status not in {'paid', 'partial'}:
        raise BusinessInvariantError(
            'Só pagamentos efectuados podem ser estornados',
            code='payment.reverse_invalid_status',
            context={'status': payment.status},
        )
    contract = await db.get(Contract, payment.contract_id)
    if not contract or contract.status == 'paid_off':
        raise BusinessInvariantError(
            'Não é possível estornar pagamentos de contrato quitado',
            code='payment.reverse_paid_off_contract',
            context={'contract_id': str(payment.contract_id)},
        )
    if ctx.amount is not None and ctx.amount < 0:
        raise BusinessInvariantError(
            'NEGATIVE BALANCE: valor de estorno inválido',
            code='payment.reverse_negative',
        )
    paid = Decimal(str(payment.amount_paid or 0))
    if ctx.amount is not None and ctx.amount > paid:
        raise BusinessInvariantError(
            'Valor de estorno excede o valor pago',
            code='payment.reverse_exceeds_paid',
            context={'amount': str(ctx.amount), 'paid': str(paid)},
        )
