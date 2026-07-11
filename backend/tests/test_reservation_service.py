from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from app.modules.reservations.services.reservation_service import ReservationService
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError


@pytest.mark.asyncio
async def test_assert_lot_available_rejects_sold_lot():
    lot = SimpleNamespace(deleted_at=None, status='sold', id='lot-1')
    with pytest.raises(WorkflowRuleViolationError, match='disponível'):
        await ReservationService._assert_lot_available(None, lot)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_assert_lot_available_rejects_duplicate_active_reservation():
    lot = SimpleNamespace(deleted_at=None, status='reserved', id=uuid4())
    existing = SimpleNamespace(id=uuid4())

    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = existing
    mock_db = AsyncMock()
    mock_db.execute.return_value = mock_result

    with pytest.raises(WorkflowRuleViolationError, match='reserva activa'):
        await ReservationService._assert_lot_available(mock_db, lot)


@pytest.mark.asyncio
async def test_ensure_for_workflow_returns_existing_without_duplicate():
    instance = SimpleNamespace(
        id=uuid4(),
        lot_id=uuid4(),
        client_id=uuid4(),
        lead_id=uuid4(),
        owner_id=uuid4(),
        started_by_id=None,
    )
    existing = SimpleNamespace(
        id=uuid4(),
        workflow_instance_id=None,
        lead_id=None,
    )

    with patch.object(
        ReservationService,
        '_get_active_for_workflow',
        new=AsyncMock(return_value=existing),
    ):
        mock_db = AsyncMock()
        result = await ReservationService.ensure_for_workflow(mock_db, instance)

    assert result is existing
    assert existing.workflow_instance_id == instance.id
    assert existing.lead_id == instance.lead_id
    mock_db.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_ensure_for_workflow_skips_without_lot_or_client():
    instance = SimpleNamespace(
        id=uuid4(),
        lot_id=None,
        client_id=uuid4(),
        lead_id=None,
        owner_id=None,
        started_by_id=None,
    )
    mock_db = AsyncMock()
    assert await ReservationService.ensure_for_workflow(mock_db, instance) is None
    mock_db.add.assert_not_called()

    instance.lot_id = uuid4()
    instance.client_id = None
    assert await ReservationService.ensure_for_workflow(mock_db, instance) is None
    mock_db.add.assert_not_called()


@pytest.mark.asyncio
async def test_mark_converted_for_workflow_updates_active_reservation():
    instance = SimpleNamespace(id=uuid4(), lot_id=uuid4())
    reservation = SimpleNamespace(id=uuid4(), status='active')

    with patch.object(
        ReservationService,
        '_get_active_for_workflow',
        new=AsyncMock(return_value=reservation),
    ), patch(
        'app.modules.reservations.services.reservation_service.AuditService.log',
        new=AsyncMock(),
    ):
        mock_db = AsyncMock()
        result = await ReservationService.mark_converted_for_workflow(mock_db, instance)

    assert result is reservation
    assert reservation.status == ReservationService.CONVERTED_STATUS
    mock_db.flush.assert_awaited_once()
