"""Integração: associar lote (PATCH /link) e avançar para Reserva."""

import uuid
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.permissions import PermissionCode
from app.models.crm import Lead
from app.models.real_estate import Lot
from app.models.user import User
from app.modules.crm.schemas.lead import LeadCreate
from app.modules.crm.services.lead_service import LeadService
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.schemas.workflow import WorkflowAdvanceRequest
from app.modules.workflow.services.sale_workflow_engine import SaleWorkflowEngine
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService

ADMIN_PERMS = {p.value for p in PermissionCode}


async def _qualified_workflow(session, suffix: str):
    admin = (
        await session.execute(select(User).where(User.email == 'admin@fglc.com'))
    ).scalar_one()
    dev_id = (
        await session.execute(
            select(Lot.development_id).where(Lot.deleted_at.is_(None)).limit(1)
        )
    ).scalar_one()
    lot = Lot(
        development_id=dev_id,
        lot_number=f'LNK-{suffix}',
        lot_type='residential',
        area=Decimal('100'),
        price=Decimal('250000'),
        status='available',
    )
    session.add(lot)
    await session.flush()
    lead = await LeadService.create(
        session,
        LeadCreate(
            full_name=f'Link {suffix}',
            email=f'link-{suffix}@example.com',
            phone='+258840000088',
            origin='website',
            development_id=dev_id,
            owner_id=admin.id,
        ),
        owner_id=admin.id,
    )
    await session.commit()
    wf = await SaleWorkflowService.get_latest_by_lead(session, lead.id)
    instance_id = wf.id
    for _ in range(3):
        inst = await SaleWorkflowService.get_by_id(session, instance_id)
        await SaleWorkflowEngine.advance(
            session,
            instance_id,
            WorkflowAdvanceRequest(expected_state=inst.current_state),
            user_id=admin.id,
            user_permissions=ADMIN_PERMS,
        )
        await session.commit()
    inst = await SaleWorkflowService.get_by_id(session, instance_id)
    assert inst.current_state == SaleLotState.QUALIFIED
    assert inst.lot_id is None
    return admin.id, instance_id, lot.id


@pytest.mark.asyncio
async def test_link_lot_clears_command_blocker_and_allows_reservation():
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, instance_id, lot_id = await _qualified_workflow(session, suffix)

        blocked = await SaleWorkflowEngine.get_command(
            session, instance_id, user_permissions=ADMIN_PERMS
        )
        assert blocked.can_advance is False
        assert 'Associe um lote antes de reservar' in blocked.blockers

        await SaleWorkflowService.link_entities(
            session, instance_id, lot_id=lot_id, user_id=user_id
        )
        await session.commit()

        ready = await SaleWorkflowEngine.get_command(
            session, instance_id, user_permissions=ADMIN_PERMS
        )
        assert ready.can_advance is True
        assert 'Associe um lote antes de reservar' not in ready.blockers

        inst = await SaleWorkflowService.get_by_id(session, instance_id)
        result = await SaleWorkflowEngine.advance(
            session,
            instance_id,
            WorkflowAdvanceRequest(expected_state=inst.current_state),
            user_id=user_id,
            user_permissions=ADMIN_PERMS,
        )
        await session.commit()

        assert result.advanced is True
        assert result.workflow.current_state == SaleLotState.RESERVATION
        assert result.workflow.lot_id == lot_id


@pytest.mark.asyncio
async def test_available_lots_includes_linked_lot():
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, instance_id, lot_id = await _qualified_workflow(session, suffix)
        await SaleWorkflowService.link_entities(
            session, instance_id, lot_id=lot_id, user_id=user_id
        )
        await session.commit()

        lots = await SaleWorkflowService.list_available_lots(session, instance_id)
        lot_ids = {item.id for item in lots.items}
        assert lot_id in lot_ids


@pytest.mark.asyncio
async def test_available_lots_search_requires_min_length():
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        _, instance_id, _ = await _qualified_workflow(session, suffix)

        short = await SaleWorkflowService.list_available_lots(session, instance_id, search='V')
        assert short.items == []

        results = await SaleWorkflowService.list_available_lots(
            session, instance_id, search='LNK', limit=20
        )
        assert len(results.items) <= 20
        assert any('LNK' in item.lot_number for item in results.items)
