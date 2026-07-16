from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit_service import AuditService
from app.models.finance_receivables import PaymentAllocation
from app.models.real_estate import Payment, Receipt
from app.modules.finance.constants import CASH_PAYMENT_METHOD
from app.modules.finance.services.calculator import FinanceCalculator
from app.modules.finance.services.cash_service import CashService
from app.modules.finance.services.interest_engine import InterestEngine
from app.modules.finance.services.receivable_service import ReceivableService
from app.modules.sales.schemas.sale import PaymentRegister
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError


class FinancialEngine:
    """Motor central de pagamentos — suporta parciais, juros, multas e cobranças."""

    @staticmethod
    async def _assert_cash_session(db: AsyncSession, payment_method: str | None) -> None:
        if payment_method != CASH_PAYMENT_METHOD:
            return
        if await CashService.get_open_session(db) is None:
            raise WorkflowRuleViolationError(
                'Caixa deve estar aberta para pagamentos em numerário'
            )

    @staticmethod
    def _allocate_payment(
        increment: Decimal,
        payment: Payment,
        *,
        allocation_target: str | None = None,
    ) -> list[tuple[str, Decimal]]:
        """Ordem padrão: multa → juros → principal. Ou alvo específico."""
        remaining = increment
        allocations: list[tuple[str, Decimal]] = []

        def take(target: str, owed: Decimal) -> None:
            nonlocal remaining
            if remaining <= 0 or owed <= 0:
                return
            portion = min(remaining, owed)
            if portion > 0:
                allocations.append((target, portion))
                remaining -= portion

        penalty_owed = Decimal(str(payment.penalty_amount or 0))
        interest_owed = Decimal(str(payment.accrued_interest or 0))
        principal_owed = max(
            Decimal(str(payment.original_amount or payment.amount_due))
            - Decimal(str(payment.amount_paid or 0)),
            Decimal('0'),
        )

        if allocation_target == 'penalty':
            take('penalty', penalty_owed)
        elif allocation_target == 'interest':
            take('interest', interest_owed)
        elif allocation_target == 'principal':
            take('principal', principal_owed)
        else:
            take('penalty', penalty_owed)
            take('interest', interest_owed)
            take('principal', principal_owed)

        if remaining > 0 and allocation_target is None:
            allocations.append(('principal', remaining))
        elif remaining > 0:
            raise WorkflowRuleViolationError(
                f'Valor excede o saldo disponível para {allocation_target}'
            )
        return allocations

    @staticmethod
    async def register_payment(
        db: AsyncSession,
        contract,
        payment: Payment,
        data: PaymentRegister,
        *,
        user_id: UUID | None,
    ) -> tuple[Payment, Receipt]:
        if payment.status in {'paid', 'cancelled', 'refunded'}:
            raise WorkflowRuleViolationError('Prestação já está paga' if payment.status == 'paid' else 'Prestação não aceita pagamentos neste estado')

        await FinancialEngine._assert_cash_session(db, data.payment_method)

        increment = Decimal(str(data.amount_paid))
        if increment <= 0:
            raise WorkflowRuleViolationError('Valor pago deve ser maior que zero')

        development = await InterestEngine.get_development_for_contract(contract, db)
        interest, penalty = InterestEngine.accrue_for_payment(payment, development)
        if interest > Decimal(str(payment.accrued_interest or 0)):
            payment.accrued_interest = interest
        if penalty > Decimal(str(payment.penalty_amount or 0)):
            payment.penalty_amount = penalty
        if FinanceCalculator.is_overdue(payment) and payment.status == 'pending':
            payment.status = 'overdue'

        if data.discount_amount > 0:
            payment.discount_amount = Decimal(str(data.discount_amount))

        owed_before = FinanceCalculator.amount_owed(payment)
        if increment > owed_before and not data.allow_overpayment:
            raise WorkflowRuleViolationError(
                'Valor excede o saldo em dívida — confirme pagamento a maior'
            )

        allocations = FinancialEngine._allocate_payment(
            increment, payment, allocation_target=data.allocation_target
        )

        now = datetime.now(UTC)
        previous_paid = Decimal(str(payment.amount_paid or 0))
        principal_paid = sum(a for t, a in allocations if t == 'principal')
        payment.amount_paid = previous_paid + principal_paid
        payment.payment_method = data.payment_method
        payment.bank_reference = data.bank_reference
        if data.notes:
            payment.notes = data.notes

        payment.current_balance = FinanceCalculator.current_balance(payment)
        if payment.current_balance <= Decimal('0'):
            payment.status = 'paid'
            payment.paid_at = now
            payment.liquidated_at = now
        else:
            payment.status = 'partial'

        receipt = Receipt(
            receipt_number=await SaleFinanceHelper.next_receipt_number(db),
            payment_id=payment.id,
            issued_by_id=user_id,
            issued_at=now,
            amount=increment,
            status='issued',
        )
        db.add(receipt)
        await db.flush()

        await FinancialEngine._store_receipt_pdf(
            db,
            receipt=receipt,
            contract=contract,
            payment=payment,
            user_id=user_id,
        )

        for alloc_type, amount in allocations:
            db.add(
                PaymentAllocation(
                    receipt_id=receipt.id,
                    payment_id=payment.id,
                    allocation_type=alloc_type,
                    amount=amount,
                )
            )

        receivable = await ReceivableService.sync_for_payment(
            db, contract, payment, origin='partial_payment'
        )

        event_type = 'partial_payment' if payment.status == 'partial' else 'settlement'
        await ReceivableService.log_event(
            db,
            contract_id=contract.id,
            event_type=event_type,
            user_id=user_id,
            payment_id=payment.id,
            receivable_id=receivable.id if receivable else None,
            receipt_id=receipt.id,
            amount=increment,
            metadata={
                'allocations': {t: str(a) for t, a in allocations},
                'balance_after': str(payment.current_balance),
                'status': payment.status,
            },
        )

        await AuditService.log(
            db,
            user_id=user_id,
            action='payment.pay',
            entity_name='payment',
            entity_id=payment.id,
            new_values={
                'increment': str(increment),
                'total_paid': str(payment.amount_paid),
                'status': payment.status,
                'current_balance': str(payment.current_balance),
            },
        )
        await AuditService.log(
            db,
            user_id=user_id,
            action='receipt.issue',
            entity_name='receipt',
            entity_id=receipt.id,
            new_values={'receipt_number': receipt.receipt_number, 'amount': str(increment)},
        )
        await db.refresh(payment)
        return payment, receipt

    @staticmethod
    async def _store_receipt_pdf(
        db: AsyncSession,
        *,
        receipt: Receipt,
        contract,
        payment: Payment,
        user_id: UUID | None,
    ) -> None:
        """Gera PDF do recibo e associa em documents (RN-REC-04)."""
        from pathlib import Path

        from app.core.config import settings
        from app.core.simple_pdf import build_text_pdf
        from app.models.real_estate import Document

        lines = [
            f'Recibo: {receipt.receipt_number}',
            f'Contrato: {contract.contract_number}',
            f'Prestação / pagamento: {payment.id}',
            f'Valor: {receipt.amount} MT',
            f'Emitido em: {receipt.issued_at.isoformat()}',
            f'Estado: {receipt.status}',
        ]
        pdf = build_text_pdf('Recibo de Pagamento — FGLC', lines)
        uploads = Path(settings.upload_dir) / 'receipts'
        uploads.mkdir(parents=True, exist_ok=True)
        file_name = f'{receipt.receipt_number}.pdf'
        relative = f'receipts/{file_name}'
        (Path(settings.upload_dir) / relative).write_bytes(pdf)

        db.add(
            Document(
                title=f'Recibo {receipt.receipt_number}',
                document_type='receipt',
                file_name=file_name,
                file_path=relative,
                mime_type='application/pdf',
                file_size=len(pdf),
                uploaded_by_id=user_id,
                receipt_id=receipt.id,
            )
        )
        await db.flush()
        await AuditService.log(
            db,
            user_id=user_id,
            action='receipt.pdf_generated',
            entity_name='receipt',
            entity_id=receipt.id,
            new_values={'file_path': relative},
        )
