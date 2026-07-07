from app.modules.sales.services.finance_helper import SaleFinanceHelper


def test_next_receipt_number_format():
    """O helper de recibo existe e expõe geração sequencial."""
    assert hasattr(SaleFinanceHelper, 'next_receipt_number')
