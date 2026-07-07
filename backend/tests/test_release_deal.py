"""Testes do módulo Deal / Negócio (Release 0.1)."""

from app.modules.workflow.definitions.sale_lot import SALE_LOT_DEFINITION


def test_deal_workflow_code():
    assert SALE_LOT_DEFINITION.code == 'sale_lot'


def test_deal_workflow_initial_state_is_lead():
    from app.modules.workflow.definitions.sale_lot_states import SaleLotState

    assert SALE_LOT_DEFINITION.initial_state == SaleLotState.LEAD
