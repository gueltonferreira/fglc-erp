from types import SimpleNamespace

import pytest

from app.modules.sales.services.finance_helper import SaleFinanceHelper


def test_down_payment_installment_is_null():
    assert SaleFinanceHelper.DOWN_PAYMENT_INSTALLMENT is None


def test_is_down_payment_paid_detects_entrada():
    contract = SimpleNamespace(
        payments=[
            SimpleNamespace(
                deleted_at=None,
                installment_number=None,
                status='paid',
                amount_due=100,
                amount_paid=100,
            )
        ]
    )
    assert SaleFinanceHelper.is_down_payment_paid(contract) is True
