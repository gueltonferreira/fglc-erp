"""Prevention: lot status and open workflows must stay consistent."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.real_estate import Lot, Reservation
from app.models.workflow import WorkflowInstance
from app.modules.reservations.services.reservation_service import ReservationService
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.services.lot_consistency import LotConsistencyService
from app.platform.tenancy.context import tenant_context
from app.platform.tenancy.service import ensure_default_tenant, tenant_to_context
from app.services.lot_service import LotService


@pytest.mark.asyncio
async def test_repair_syncs_available_lot_with_open_reservation_workflow():
    async with AsyncSessionLocal() as db:
        tenant = await ensure_default_tenant(db)
        await db.commit()
    with tenant_context(tenant_to_context(tenant)):
        async with AsyncSessionLocal() as db:
            lot = (
                await db.execute(
                    select(Lot).where(Lot.status == 'available', Lot.deleted_at.is_(None)).limit(1)
                )
            ).scalar_one_or_none()
            if not lot:
                pytest.skip('no available lot')
            # Simulate the production desync
            wf = WorkflowInstance(
                reference_number=f'WF-TEST-{uuid4().hex[:8]}',
                workflow_type='sale_lot',
                current_state=SaleLotState.RESERVATION,
                subject_type='lead',
                subject_id=uuid4(),
                lot_id=lot.id,
                development_id=lot.development_id,
                version=1,
            )
            db.add(wf)
            lot.status = 'available'
            await db.flush()
            stats = await LotConsistencyService.repair(db)
            await db.refresh(lot)
            assert lot.status == 'reserved'
            assert stats['still_inconsistent'] == 0
            # cleanup
            wf.current_state = SaleLotState.CANCELLED
            wf.cancelled_at = datetime.now(UTC)
            wf.cancelled_reason = 'test cleanup'
            lot.status = 'available'
            await db.commit()


@pytest.mark.asyncio
async def test_available_list_excludes_lots_with_open_reservation_workflows():
    async with AsyncSessionLocal() as db:
        tenant = await ensure_default_tenant(db)
        await db.commit()
    with tenant_context(tenant_to_context(tenant)):
        async with AsyncSessionLocal() as db:
            lot = (
                await db.execute(
                    select(Lot).where(Lot.status == 'available', Lot.deleted_at.is_(None)).limit(1)
                )
            ).scalar_one_or_none()
            if not lot:
                pytest.skip('no available lot')
            wf = WorkflowInstance(
                reference_number=f'WF-TEST-{uuid4().hex[:8]}',
                workflow_type='sale_lot',
                current_state=SaleLotState.RESERVATION,
                subject_type='lead',
                subject_id=uuid4(),
                lot_id=lot.id,
                development_id=lot.development_id,
                version=1,
            )
            db.add(wf)
            lot.status = 'available'
            await db.flush()
            items, _ = await LotService.list(db, skip=0, limit=200, status='available')
            assert all(i.id != lot.id for i in items)
            wf.current_state = SaleLotState.CANCELLED
            wf.cancelled_at = datetime.now(UTC)
            wf.cancelled_reason = 'test cleanup'
            await db.commit()
