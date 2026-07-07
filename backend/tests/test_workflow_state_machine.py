"""
Smoke tests for the generic workflow state machine.

These tests document the CURRENT behaviour of the sale_lot definition.
They must not change business rules — only assert what already exists.
"""

import pytest

from app.modules.workflow.definitions.sale_lot import SALE_LOT_DEFINITION
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.domain.exceptions import InvalidTransitionError


def test_initial_state_is_lead() -> None:
    assert SALE_LOT_DEFINITION.initial_state == SaleLotState.LEAD


def test_valid_forward_transition_is_allowed() -> None:
    # Lead -> Qualificado is part of the main path and must not raise.
    SALE_LOT_DEFINITION.validate_transition(
        SaleLotState.LEAD, SaleLotState.QUALIFIED
    )


def test_backward_transition_is_rejected() -> None:
    # Quitado -> Lead is a regression and must be blocked.
    with pytest.raises(InvalidTransitionError):
        SALE_LOT_DEFINITION.validate_transition(
            SaleLotState.PAID_OFF, SaleLotState.LEAD
        )


def test_skipping_states_is_rejected() -> None:
    # Contrato Assinado -> Reserva is not a valid edge.
    with pytest.raises(InvalidTransitionError):
        SALE_LOT_DEFINITION.validate_transition(
            SaleLotState.CONTRACT_SIGNED, SaleLotState.RESERVATION
        )


def test_terminal_states_have_no_outgoing_transitions() -> None:
    assert SALE_LOT_DEFINITION.is_terminal(SaleLotState.COMPLETED)
    assert SALE_LOT_DEFINITION.is_terminal(SaleLotState.CANCELLED)
    assert SALE_LOT_DEFINITION.allowed_targets(SaleLotState.COMPLETED) == []


def test_cancellation_is_reachable_from_active_states() -> None:
    assert SaleLotState.CANCELLED in SALE_LOT_DEFINITION.allowed_targets(
        SaleLotState.RESERVATION
    )
