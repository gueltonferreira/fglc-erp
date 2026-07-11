from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

from app.modules.workflow.definitions.sale_lot_states import SaleLotState, next_state
from app.modules.workflow.services.sale_workflow_engine import SaleWorkflowEngine


def test_next_state_linear_path():
    assert next_state(SaleLotState.LEAD) == SaleLotState.VISIT_SCHEDULED
    assert next_state(SaleLotState.VISIT_SCHEDULED) == SaleLotState.VISIT_COMPLETED
    assert next_state(SaleLotState.QUALIFIED) == SaleLotState.RESERVATION
    assert next_state(SaleLotState.CONTRACT_SIGNED) == SaleLotState.PAYMENT_PLAN
    assert next_state(SaleLotState.COMPLETED) is None


def test_next_pending_payment_prioritizes_down_payment():
    contract = SimpleNamespace(
        payments=[
            SimpleNamespace(
                id=uuid4(),
                deleted_at=None,
                status='pending',
                installment_number=1,
                due_date=date(2026, 2, 1),
                original_amount=Decimal('105000'),
                amount_due=Decimal('105000'),
                current_balance=Decimal('105000'),
                amount_paid=Decimal('0'),
                accrued_interest=Decimal('0'),
                penalty_amount=Decimal('0'),
                discount_amount=Decimal('0'),
                sort_order=1,
            ),
            SimpleNamespace(
                id=uuid4(),
                deleted_at=None,
                status='pending',
                installment_number=None,
                due_date=date(2026, 1, 1),
                original_amount=Decimal('90000'),
                amount_due=Decimal('90000'),
                current_balance=Decimal('90000'),
                amount_paid=Decimal('0'),
                accrued_interest=Decimal('0'),
                penalty_amount=Decimal('0'),
                discount_amount=Decimal('0'),
                sort_order=0,
            ),
        ]
    )
    payment = SaleWorkflowEngine._next_pending_payment(contract)
    assert payment.installment_number is None
    assert payment.amount_due == Decimal('90000')
