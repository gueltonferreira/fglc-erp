"""Workflow final: documentação + serviços pós-venda independentes."""

import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.permissions import PermissionCode
from app.models.user import User
from app.modules.documentation.services.documentation_service import SaleDocumentationService
from app.modules.post_sale.schemas.service import DuatRequest, PostSalePaymentRegister
from app.modules.post_sale.services.service_manager import PostSaleServiceManager
from app.modules.sales.schemas.sale import PaymentRegister
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError
from app.modules.workflow.schemas.workflow import WorkflowAdvanceRequest
from app.modules.workflow.services.sale_workflow_engine import SaleWorkflowEngine
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService
from app.services.dashboard_service import DashboardService
from app.services.permission_service import PermissionService
from tests.test_sale_payment_plan_flow import _workflow_at_contract_signed

ADMIN_PERMS = {p.value for p in PermissionCode}


async def _advance_to_state(session, instance_id, user_id, target_state: str):
    inst = await SaleWorkflowService.get_by_id(session, instance_id)
    while inst.current_state != target_state:
        if inst.current_state == SaleLotState.IN_PAYMENT:
            contract = await SaleFinanceHelper.get_contract_by_workflow(session, instance_id)
            pending = [p for p in contract.payments if p.deleted_at is None and p.status == 'pending']
            if pending:
                await SaleWorkflowEngine.advance(
                    session,
                    instance_id,
                    WorkflowAdvanceRequest(
                        expected_state=inst.current_state,
                        payment=PaymentRegister(
                            amount_paid=pending[0].amount_due, payment_method='numerario'
                        ),
                    ),
                    user_id=user_id,
                    user_permissions=ADMIN_PERMS,
                )
                await session.commit()
                inst = await SaleWorkflowService.get_by_id(session, instance_id)
                continue
        await SaleWorkflowEngine.advance(
            session,
            instance_id,
            WorkflowAdvanceRequest(expected_state=inst.current_state),
            user_id=user_id,
            user_permissions=ADMIN_PERMS,
        )
        await session.commit()
        inst = await SaleWorkflowService.get_by_id(session, instance_id)


@pytest.mark.asyncio
async def test_documentation_state_completes_without_duat_blocker():
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, instance_id, _ = await _workflow_at_contract_signed(session, suffix)
        await _advance_to_state(session, instance_id, user_id, SaleLotState.LOT_DELIVERED)

        inst = await SaleWorkflowService.get_by_id(session, instance_id)
        assert inst.current_state == SaleLotState.LOT_DELIVERED

        cmd = await SaleWorkflowEngine.get_command(session, instance_id, user_permissions=ADMIN_PERMS)
        assert cmd.action_label == 'Registar Documentação'

        await SaleWorkflowEngine.advance(
            session,
            instance_id,
            WorkflowAdvanceRequest(expected_state=inst.current_state),
            user_id=user_id,
            user_permissions=ADMIN_PERMS,
        )
        await session.commit()
        inst = await SaleWorkflowService.get_by_id(session, instance_id)
        assert inst.current_state == SaleLotState.DOCUMENTATION

        cmd_blocked = await SaleWorkflowEngine.get_command(session, instance_id, user_permissions=ADMIN_PERMS)
        assert not cmd_blocked.can_advance
        assert any('documento' in b.lower() for b in cmd_blocked.blockers)

        with pytest.raises(WorkflowRuleViolationError):
            await SaleWorkflowEngine.advance(
                session,
                instance_id,
                WorkflowAdvanceRequest(expected_state=inst.current_state),
                user_id=user_id,
                user_permissions=ADMIN_PERMS,
            )

        await SaleDocumentationService.register(
            session,
            instance_id,
            document_type='delivery_act',
            reference_number='DOC-001',
            issued_at=date.today(),
            notes=None,
            file_name='auto.pdf',
            file_content=b'%PDF-1.4 test',
            mime_type='application/pdf',
            user_id=user_id,
        )
        await session.commit()

        inst = await SaleWorkflowService.get_by_id(session, instance_id)
        result = await SaleWorkflowEngine.advance(
            session,
            instance_id,
            WorkflowAdvanceRequest(expected_state=inst.current_state),
            user_id=user_id,
            user_permissions=ADMIN_PERMS,
        )
        await session.commit()
        assert result.workflow.current_state == SaleLotState.COMPLETED


@pytest.mark.asyncio
async def test_duat_post_sale_billing_flow():
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        admin = (await session.execute(select(User).where(User.email == 'admin@fglc.com'))).scalar_one()
        user_id, instance_id, _ = await _workflow_at_contract_signed(session, suffix)

        service = await PostSaleServiceManager.request_duat(
            session,
            DuatRequest(
                workflow_instance_id=instance_id,
                handled_by_fglc=True,
                amount=Decimal('15000'),
            ),
            user_id=admin.id,
        )
        await session.commit()
        assert service.service_type == 'duat'
        assert service.status == 'pending_payment'

        paid = await PostSaleServiceManager.register_payment(
            session,
            service.id,
            PostSalePaymentRegister(amount_paid=Decimal('15000'), payment_method='numerario'),
            user_id=admin.id,
        )
        await session.commit()
        assert paid.status == 'in_progress'

        closed = await PostSaleServiceManager.close_service(session, service.id, user_id=admin.id)
        await session.commit()
        assert closed.status == 'completed'

        stats = await DashboardService.get_stats(session)
        assert stats.post_sale_revenue >= Decimal('15000')


@pytest.mark.asyncio
async def test_duat_request_without_fglc_only_registers():
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        admin = (await session.execute(select(User).where(User.email == 'admin@fglc.com'))).scalar_one()
        _, instance_id, _ = await _workflow_at_contract_signed(session, suffix)

        service = await PostSaleServiceManager.request_duat(
            session,
            DuatRequest(workflow_instance_id=instance_id, handled_by_fglc=False),
            user_id=admin.id,
        )
        await session.commit()
        assert service.status == 'registered'
        assert service.charges == []


@pytest.mark.asyncio
async def test_administrator_has_documentation_permissions():
    async with AsyncSessionLocal() as session:
        admin = (await session.execute(select(User).where(User.email == 'admin@fglc.com'))).scalar_one()
        permissions = await PermissionService.get_user_permissions(session, admin)
        assert 'documents.create' in permissions
        assert 'documents.upload' in permissions
