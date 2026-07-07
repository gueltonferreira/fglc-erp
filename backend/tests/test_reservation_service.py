from types import SimpleNamespace

import pytest

from app.modules.reservations.services.reservation_service import ReservationService
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError


@pytest.mark.asyncio
async def test_assert_lot_available_rejects_sold_lot():
    lot = SimpleNamespace(deleted_at=None, status='sold', id='lot-1')
    with pytest.raises(WorkflowRuleViolationError, match='disponível'):
        await ReservationService._assert_lot_available(None, lot)  # type: ignore[arg-type]
