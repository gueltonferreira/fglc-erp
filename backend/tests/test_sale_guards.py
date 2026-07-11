import pytest

from app.modules.workflow.definitions.sale_lot import SALE_LOT_DEFINITION
from app.modules.workflow.definitions.sale_lot_states import SaleLotState


def test_sale_lot_main_path_length():
    assert len(SALE_LOT_DEFINITION.transitions) == 14


def test_lead_advances_to_visit_scheduled():
    SALE_LOT_DEFINITION.validate_transition(SaleLotState.LEAD, SaleLotState.VISIT_SCHEDULED)


def test_qualified_advances_to_reservation():
    SALE_LOT_DEFINITION.validate_transition(SaleLotState.QUALIFIED, SaleLotState.RESERVATION)


def test_reservation_branches_to_entrada_or_paid_off():
    allowed = SALE_LOT_DEFINITION.allowed_targets(SaleLotState.RESERVATION)
    assert SaleLotState.ENTRADA_RECEBIDA in allowed
    assert SaleLotState.PAID_OFF in allowed


def test_paid_off_branches_by_payment_path():
    allowed = SALE_LOT_DEFINITION.allowed_targets(SaleLotState.PAID_OFF)
    assert SaleLotState.LOT_DELIVERED in allowed
    assert SaleLotState.CONTRACT_SIGNED in allowed


def test_cancel_allowed_from_reservation():
    assert SaleLotState.CANCELLED in SALE_LOT_DEFINITION.allowed_targets(SaleLotState.RESERVATION)
