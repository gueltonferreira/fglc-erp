"""Plano de pagamentos flexível — valores e datas livres."""

import calendar
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit_service import AuditService
from app.models.real_estate import Contract, Payment
from app.modules.finance.constants import MAX_INSTALLMENTS, MIN_INSTALLMENTS, PLAN_FREQUENCIES
from app.modules.finance.services.calculator import FinanceCalculator
from app.modules.finance.services.receivable_service import ReceivableService
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError


class PlanService:
    @staticmethod
    def _quantize(value: Decimal) -> Decimal:
        return value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    @staticmethod
    def _add_months(base: date, months: int) -> date:
        year = base.year + (base.month - 1 + months) // 12
        month = (base.month - 1 + months) % 12 + 1
        last_day = calendar.monthrange(year, month)[1]
        return date(year, month, min(base.day, last_day))

    @staticmethod
    def _frequency_delta(frequency: str) -> tuple[str, int]:
        mapping = {
            'weekly': ('days', 7),
            'biweekly': ('days', 14),
            'monthly': ('months', 1),
            'quarterly': ('months', 3),
            'semiannual': ('months', 6),
            'annual': ('months', 12),
        }
        return mapping.get(frequency, ('months', 1))

    @staticmethod
    def validate_plan_sum(
        contract: Contract,
        items: list[dict],
        *,
        include_down_payment: bool = True,
    ) -> None:
        total = Decimal(str(contract.total_amount))
        down = Decimal(str(contract.down_payment)) if include_down_payment else Decimal('0')
        installments_sum = sum(Decimal(str(i['amount_due'])) for i in items if i.get('installment_number') is not None)
        entrada_items = [i for i in items if i.get('installment_number') is None]
        entrada_sum = sum(Decimal(str(i['amount_due'])) for i in entrada_items)
        expected = down if include_down_payment else Decimal('0')
        if entrada_sum > 0 and entrada_sum != expected and include_down_payment:
            expected = entrada_sum
        if PlanService._quantize(entrada_sum + installments_sum) != PlanService._quantize(total):
            raise WorkflowRuleViolationError(
                'A soma das prestações + entrada deve igualar o valor do contrato'
            )

    @staticmethod
    def suggest_equal_plan(
        *,
        total_amount: Decimal,
        down_payment: Decimal,
        installment_count: int,
        contract_date: date,
        frequency: str = 'monthly',
    ) -> list[dict]:
        if installment_count < MIN_INSTALLMENTS or installment_count > MAX_INSTALLMENTS:
            raise WorkflowRuleViolationError(
                f'Número de prestações deve ser entre {MIN_INSTALLMENTS} e {MAX_INSTALLMENTS}'
            )
        plan: list[dict] = []
        if down_payment > 0:
            plan.append({
                'installment_number': None,
                'due_date': contract_date,
                'amount_due': PlanService._quantize(down_payment),
                'notes': None,
            })
        balance = total_amount - down_payment
        if balance <= 0:
            return plan
        per = PlanService._quantize(balance / Decimal(installment_count))
        allocated = Decimal('0')
        unit, step = PlanService._frequency_delta(frequency)
        for index in range(1, installment_count + 1):
            if unit == 'months':
                due = PlanService._add_months(contract_date, step * index)
            else:
                from datetime import timedelta
                due = contract_date + timedelta(days=step * index)
            amount = PlanService._quantize(balance - allocated) if index == installment_count else per
            if index < installment_count:
                allocated += amount
            plan.append({
                'installment_number': index,
                'due_date': due,
                'amount_due': amount,
                'notes': None,
                'sort_order': index,
            })
        return plan

    @staticmethod
    async def _create_payment_row(
        db: AsyncSession,
        contract: Contract,
        item: dict,
        sort_order: int,
    ) -> Payment:
        amount = PlanService._quantize(Decimal(str(item['amount_due'])))
        payment = Payment(
            contract_id=contract.id,
            payment_number=await SaleFinanceHelper.next_payment_number(db),
            installment_number=item.get('installment_number'),
            due_date=item['due_date'],
            original_amount=amount,
            amount_due=amount,
            current_balance=amount,
            status='pending',
            sort_order=item.get('sort_order', sort_order),
            notes=item.get('notes'),
        )
        db.add(payment)
        await db.flush()
        return payment

    @staticmethod
    async def apply_custom_plan(
        db: AsyncSession,
        contract: Contract,
        items: list[dict],
        *,
        user_id: UUID | None,
        replace_future_only: bool = False,
    ) -> list[Payment]:
        PlanService.validate_plan_sum(contract, items)
        if replace_future_only:
            for p in contract.payments:
                if p.deleted_at is None and p.status in {'pending', 'renegotiated'}:
                    p.status = 'cancelled'
        else:
            for p in contract.payments:
                if p.deleted_at is None and p.status == 'pending' and p.installment_number is not None:
                    p.status = 'cancelled'

        created: list[Payment] = []
        for idx, item in enumerate(items):
            if replace_future_only and item.get('installment_number') is None:
                continue
            payment = await PlanService._create_payment_row(db, contract, item, idx)
            created.append(payment)

        contract.installment_count = len([i for i in items if i.get('installment_number') is not None])
        await db.flush()
        await ReceivableService.log_event(
            db,
            contract_id=contract.id,
            event_type='plan_updated',
            user_id=user_id,
            metadata={'installments': len(created), 'replace_future_only': replace_future_only},
        )
        await AuditService.log(
            db,
            user_id=user_id,
            action='contract.payment_plan',
            entity_name='contract',
            entity_id=contract.id,
            new_values={'installments_created': len(created), 'flexible': True},
        )
        return created

    @staticmethod
    async def update_installment(
        db: AsyncSession,
        payment: Payment,
        *,
        amount_due: Decimal | None = None,
        due_date: date | None = None,
        notes: str | None = None,
        user_id: UUID | None,
    ) -> Payment:
        if payment.status in {'paid', 'partial', 'cancelled', 'refunded'}:
            raise WorkflowRuleViolationError('Prestações liquidadas ou parciais não podem ser alteradas')
        changes: dict = {}
        if amount_due is not None:
            payment.original_amount = PlanService._quantize(amount_due)
            payment.amount_due = payment.original_amount
            payment.current_balance = payment.original_amount
            changes['amount_due'] = str(amount_due)
        if due_date is not None:
            payment.due_date = due_date
            changes['due_date'] = str(due_date)
        if notes is not None:
            payment.notes = notes
            changes['notes'] = notes
        await db.flush()
        await ReceivableService.log_event(
            db,
            contract_id=payment.contract_id,
            event_type='due_date_change' if due_date else 'plan_updated',
            user_id=user_id,
            payment_id=payment.id,
            metadata=changes,
        )
        return payment

    @staticmethod
    async def split_installment(
        db: AsyncSession,
        contract: Contract,
        payment: Payment,
        parts: list[dict],
        *,
        user_id: UUID | None,
    ) -> list[Payment]:
        if payment.status not in {'pending', 'renegotiated'}:
            raise WorkflowRuleViolationError('Apenas prestações futuras podem ser divididas')
        total = sum(Decimal(str(p['amount_due'])) for p in parts)
        if total != Decimal(str(payment.amount_due)):
            raise WorkflowRuleViolationError('A soma das partes deve igualar o valor da prestação')
        payment.status = 'cancelled'
        created = []
        for idx, part in enumerate(parts):
            item = {
                'installment_number': payment.installment_number,
                'due_date': part['due_date'],
                'amount_due': part['amount_due'],
                'notes': part.get('notes'),
                'sort_order': payment.sort_order + idx,
            }
            created.append(await PlanService._create_payment_row(db, contract, item, payment.sort_order + idx))
        await ReceivableService.log_event(
            db,
            contract_id=contract.id,
            event_type='installment_split',
            user_id=user_id,
            payment_id=payment.id,
            metadata={'parts': len(parts)},
        )
        return created

    @staticmethod
    async def merge_installments(
        db: AsyncSession,
        contract: Contract,
        payment_ids: list[UUID],
        merged: dict,
        *,
        user_id: UUID | None,
    ) -> Payment:
        payments = [p for p in contract.payments if p.id in payment_ids and p.deleted_at is None]
        if len(payments) < 2:
            raise WorkflowRuleViolationError('Seleccione pelo menos duas prestações para unificar')
        if any(p.status not in {'pending', 'renegotiated'} for p in payments):
            raise WorkflowRuleViolationError('Apenas prestações futuras podem ser unificadas')
        total = sum(Decimal(str(p.amount_due)) for p in payments)
        if Decimal(str(merged['amount_due'])) != total:
            raise WorkflowRuleViolationError('Valor unificado deve igualar a soma das prestações')
        for p in payments:
            p.status = 'cancelled'
        item = {
            'installment_number': payments[0].installment_number,
            'due_date': merged['due_date'],
            'amount_due': merged['amount_due'],
            'notes': merged.get('notes'),
            'sort_order': payments[0].sort_order,
        }
        created = await PlanService._create_payment_row(db, contract, item, payments[0].sort_order)
        await ReceivableService.log_event(
            db,
            contract_id=contract.id,
            event_type='installments_merged',
            user_id=user_id,
            metadata={'merged_count': len(payments)},
        )
        return created

    @staticmethod
    def plan_summary(contract: Contract) -> dict:
        active = [p for p in contract.payments if p.deleted_at is None and p.status != 'cancelled']
        total_paid = FinanceCalculator.total_paid(contract)
        total_outstanding = FinanceCalculator.total_outstanding(contract)
        return {
            'total_contracted': str(contract.total_amount),
            'total_paid': str(total_paid),
            'balance': str(total_outstanding),
            'total_interest': str(FinanceCalculator.total_interest(contract)),
            'total_penalties': str(FinanceCalculator.total_penalties(contract)),
            'installments_count': len(active),
            'open_count': len(FinanceCalculator.open_payments(contract)),
        }
