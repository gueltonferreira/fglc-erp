from decimal import Decimal

import pytest

from app.modules.workflow.definitions.sale_lot import SALE_LOT_DEFINITION
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.domain.exceptions import InvalidTransitionError


def test_sale_lot_main_path_length():
    assert len(SALE_LOT_DEFINITION.transitions) == 12


def test_reservation_requires_next_qualified_only_from_visit():
    SALE_LOT_DEFINITION.validate_transition(
        SaleLotState.VISIT_SCHEDULED, SaleLotState.RESERVATION
    )


def test_cannot_skip_to_paid_off_from_reservation():
    with pytest.raises(InvalidTransitionError):
        SALE_LOT_DEFINITION.validate_transition(SaleLotState.RESERVATION, SaleLotState.PAID_OFF)


def test_cancel_allowed_from_reservation():
    assert SaleLotState.CANCELLED in SALE_LOT_DEFINITION.allowed_targets(SaleLotState.RESERVATION)
