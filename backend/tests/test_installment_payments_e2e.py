"""RC1 Phase 5 — installment payments production workflow regression."""

from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.permissions import PermissionCode
from app.core.rbac_sync import sync_rbac_catalog_async
from app.models.real_estate import Lot, Payment, Receipt
from app.models.user import User
from app.modules.finance.services.calculator import FinanceCalculator
from app.modules.finance_tasks.schemas import FinanceTaskConfirmRequest, FinanceTaskCreateHandoff
from app.modules.finance_tasks.services import FinanceTaskService
from app.modules.sales.schemas.finance_inputs import ContractCreate, PaymentRegister
from app.modules.sales.services.contract_service import ContractService
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.sales.services.payment_service import PaymentService
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError
from app.modules.workflow.schemas.workflow import WorkflowAdvanceRequest
from app.modules.workflow.services.sale_workflow_engine import SaleWorkflowEngine
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService
from app.platform.tenancy.context import tenant_context
from app.platform.tenancy.service import ensure_default_tenant, tenant_to_context
from app.services.dashboard_service import DashboardService
from app.services.permission_service import PermissionService

CAIXA_PERMS = {
    PermissionCode.WORKFLOW_SALES_VIEW.value,
    PermissionCode.WORKFLOW_SALES_TRANSITION_FINANCIAL.value,
    PermissionCode.PAYMENTS_CREATE.value,
}


@pytest.mark.asyncio
async def test_installment_payments_partial_full_paid_off_with_rbac():
    async with AsyncSessionLocal() as db:
        tenant = await ensure_default_tenant(db)
        await db.commit()

    with tenant_context(tenant_to_context(tenant)):
        async with AsyncSessionLocal() as db:
            await sync_rbac_catalog_async(db)
            await db.commit()

            comercial = (
                await db.execute(select(User).where(User.email == 'comercial@fglc.com'))
            ).scalar_one()
            caixa = (
                await db.execute(select(User).where(User.email == 'caixa@fglc.com'))
            ).scalar_one()
            lot = (
                await db.execute(
                    select(Lot).where(Lot.status == 'available', Lot.deleted_at.is_(None)).limit(1)
                )
            ).scalar_one_or_none()
            if not lot:
                pytest.skip('no available lot')

            sfx = uuid4().hex[:8]
            comercial_perms = set(await PermissionService.get_user_permissions(db, comercial))
            caixa_perms = set(await PermissionService.get_user_permissions(db, caixa))

            dash_before = await DashboardService.get_stats(db)

            wf = await SaleWorkflowService.reserve_from_lot(
                db,
                lot_id=lot.id,
                user_id=comercial.id,
                user_permissions=comercial_perms,
                full_name=f'Inst Phase5 {sfx}',
                phone='+258841888004',
                email=f'inst5.{sfx}@example.com',
            )
            down = (Decimal(str(lot.price)) * Decimal('0.30')).quantize(Decimal('0.01'))
            task = await FinanceTaskService.create_entrada_handoff(
                db,
                workflow_id=wf.id,
                payload=FinanceTaskCreateHandoff(
                    expected_state=SaleLotState.RESERVATION,
                    contract=ContractCreate(
                        sale_modality='installment',
                        down_payment=down,
                        installment_count=3,
                    ),
                ),
                user_id=comercial.id,
            )
            await FinanceTaskService.confirm(
                db,
                task_id=task.id,
                payload=FinanceTaskConfirmRequest(
                    payment=PaymentRegister(
                        amount_paid=down,
                        payment_method='transferencia',
                    )
                ),
                user_id=caixa.id,
                user_permissions=caixa_perms,
            )
            await db.commit()

            wf_row = await SaleWorkflowService.get_by_id(db, wf.id)
            assert wf_row.current_state == SaleLotState.ENTRADA_RECEBIDA

            for _ in range(3):
                inst = await SaleWorkflowService.get_by_id(db, wf.id)
                if inst.current_state == SaleLotState.IN_PAYMENT:
                    break
                await SaleWorkflowEngine.advance(
                    db,
                    wf.id,
                    WorkflowAdvanceRequest(expected_state=inst.current_state),
                    user_id=caixa.id,
                    user_permissions=caixa_perms,
                )
                await db.commit()

            inst = await SaleWorkflowService.get_by_id(db, wf.id)
            assert inst.current_state == SaleLotState.IN_PAYMENT

            contract = await SaleFinanceHelper.get_contract_by_workflow(db, wf.id)
            assert contract is not None
            assert ContractService.has_installment_schedule(contract)
            installments = [
                p
                for p in contract.payments
                if p.installment_number is not None and p.deleted_at is None
            ]
            assert len(installments) == 3

            first = installments[0]
            partial = first.original_amount / 2

            with pytest.raises(WorkflowRuleViolationError, match='permiss'):
                inst = await SaleWorkflowService.get_by_id(db, wf.id)
                await SaleWorkflowEngine.advance(
                    db,
                    wf.id,
                    WorkflowAdvanceRequest(
                        expected_state=inst.current_state,
                        payment=PaymentRegister(
                            amount_paid=partial,
                            payment_method='numerario',
                        ),
                    ),
                    user_id=comercial.id,
                    user_permissions=comercial_perms,
                )

            inst = await SaleWorkflowService.get_by_id(db, wf.id)
            result = await SaleWorkflowEngine.advance(
                db,
                wf.id,
                WorkflowAdvanceRequest(
                    expected_state=inst.current_state,
                    payment=PaymentRegister(
                        amount_paid=partial,
                        payment_method='numerario',
                    ),
                ),
                user_id=caixa.id,
                user_permissions=caixa_perms,
            )
            await db.commit()
            assert result.advanced is False
            assert 'payment_registered' in result.operations

            await db.refresh(first)
            assert first.status == 'partial'

            owed = FinanceCalculator.amount_owed(first)
            await PaymentService.register_payment(
                db,
                contract.id,
                first.id,
                PaymentRegister(amount_paid=owed, payment_method='numerario'),
                user_id=caixa.id,
            )
            await db.commit()
            await db.refresh(first)
            assert first.status == 'paid'

            for inst_row in installments[1:]:
                owed_n = FinanceCalculator.amount_owed(inst_row)
                await PaymentService.register_payment(
                    db,
                    contract.id,
                    inst_row.id,
                    PaymentRegister(amount_paid=owed_n, payment_method='transferencia'),
                    user_id=caixa.id,
                )
                await db.commit()

            contract = await SaleFinanceHelper.get_contract_with_payments(db, contract.id)
            assert FinanceCalculator.is_fully_paid(contract)

            inst = await SaleWorkflowService.get_by_id(db, wf.id)
            paid_off = await SaleWorkflowEngine.advance(
                db,
                wf.id,
                WorkflowAdvanceRequest(expected_state=inst.current_state),
                user_id=caixa.id,
                user_permissions=caixa_perms,
            )
            await db.commit()
            assert paid_off.advanced is True
            assert paid_off.workflow.current_state == SaleLotState.PAID_OFF

            payment_ids = [p.id for p in contract.payments if p.deleted_at is None]
            receipts = (
                await db.execute(
                    select(Receipt).where(
                        Receipt.payment_id.in_(payment_ids),
                        Receipt.deleted_at.is_(None),
                        Receipt.status != 'cancelled',
                    )
                )
            ).scalars().all()
            assert len(receipts) >= 4  # entrada + 3 installments

            paid_lines = (
                await db.execute(
                    select(Payment).where(
                        Payment.contract_id == contract.id,
                        Payment.deleted_at.is_(None),
                        Payment.status == 'paid',
                    )
                )
            ).scalars().all()
            assert len(paid_lines) >= 4

            dash_after = await DashboardService.get_stats(db)
            assert dash_after is not None
            if dash_before and dash_after:
                assert dash_after.total_received >= dash_before.total_received
