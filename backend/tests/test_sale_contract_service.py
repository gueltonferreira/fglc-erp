from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from app.modules.finance.services.calculator import FinanceCalculator
from app.modules.sales.services.contract_service import ContractService
from app.modules.sales.services.finance_helper import SaleFinanceHelper


def test_generate_payment_plan_installment():
    plan = ContractService.generate_payment_plan(
        total_amount=Decimal('1000000'),
        down_payment=Decimal('200000'),
        installment_count=4,
        contract_date=date(2026, 1, 15),
        sale_modality='installment',
    )
    assert len(plan) == 5
    assert plan[0]['installment_number'] is None
    assert plan[0]['amount_due'] == Decimal('200000.00')
    total_due = sum(item['amount_due'] for item in plan)
    assert total_due == Decimal('1000000.00')


def test_generate_payment_plan_cash():
    plan = ContractService.generate_payment_plan(
        total_amount=Decimal('500000'),
        down_payment=Decimal('500000'),
        installment_count=1,
        contract_date=date(2026, 3, 1),
        sale_modality='cash',
    )
    assert len(plan) == 1
    assert plan[0]['amount_due'] == Decimal('500000')


def test_is_fully_paid_when_all_payments_paid():
    contract = SimpleNamespace(
        sale_modality='installment',
        total_amount=Decimal('1000'),
        payments=[
            SimpleNamespace(
                deleted_at=None,
                installment_number=None,
                status='paid',
                amount_due=Decimal('200'),
                amount_paid=Decimal('200'),
            ),
            SimpleNamespace(
                deleted_at=None,
                installment_number=1,
                status='paid',
                amount_due=Decimal('800'),
                amount_paid=Decimal('800'),
            ),
        ],
    )
    assert SaleFinanceHelper.is_fully_paid(contract) is True


def test_is_fully_paid_false_when_pending_exists():
    contract = SimpleNamespace(
        sale_modality='installment',
        total_amount=Decimal('1000'),
        payments=[
            SimpleNamespace(
                deleted_at=None,
                installment_number=None,
                status='paid',
                amount_due=Decimal('200'),
                amount_paid=Decimal('200'),
            ),
            SimpleNamespace(
                deleted_at=None,
                installment_number=1,
                status='pending',
                amount_due=Decimal('800'),
                amount_paid=Decimal('0'),
            ),
        ],
    )
    assert SaleFinanceHelper.is_fully_paid(contract) is False


def test_is_down_payment_paid():
    contract = SimpleNamespace(
        payments=[
            SimpleNamespace(
                deleted_at=None,
                installment_number=None,
                status='paid',
                amount_due=Decimal('100'),
                amount_paid=Decimal('100'),
            )
        ]
    )
    assert SaleFinanceHelper.is_down_payment_paid(contract) is True


def test_has_installment_schedule():
    contract = SimpleNamespace(
        sale_modality='installment',
        payments=[
            SimpleNamespace(deleted_at=None, installment_number=None, status='paid'),
            SimpleNamespace(deleted_at=None, installment_number=1, status='pending'),
        ],
    )
    assert ContractService.has_installment_schedule(contract) is True


def test_has_installment_schedule_false_when_only_down_payment():
    contract = SimpleNamespace(
        sale_modality='installment',
        payments=[SimpleNamespace(deleted_at=None, installment_number=None, status='paid')],
    )
    assert ContractService.has_installment_schedule(contract) is False


def test_is_fully_paid_false_when_installment_plan_missing():
    contract = SimpleNamespace(
        sale_modality='installment',
        payments=[
            SimpleNamespace(
                deleted_at=None,
                installment_number=None,
                status='paid',
                amount_due=Decimal('100'),
                amount_paid=Decimal('100'),
            )
        ],
    )
    assert SaleFinanceHelper.is_fully_paid(contract) is False
