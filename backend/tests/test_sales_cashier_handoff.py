"""Sales → Cashier Finance Task handoff regression."""

from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.permissions import PermissionCode
from app.core.rbac_sync import sync_rbac_catalog_async
from app.models.finance_task import FinanceTask
from app.models.rbac import Role, RolePermission
from app.models.real_estate import Lot, Permission
from app.models.user import User
from app.modules.finance_tasks.schemas import FinanceTaskConfirmRequest, FinanceTaskCreateHandoff
from app.modules.finance_tasks.services import FinanceTaskService
from app.modules.sales.schemas.finance_inputs import ContractCreate, PaymentRegister
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService
from app.platform.tenancy.context import tenant_context
from app.platform.tenancy.service import ensure_default_tenant, tenant_to_context
from app.services.permission_service import PermissionService


@pytest.mark.asyncio
async def test_comercial_has_finance_task_create_not_confirm():
    async with AsyncSessionLocal() as session:
        await sync_rbac_catalog_async(session)
        await session.commit()
        role = (await session.execute(select(Role).where(Role.code == 'comercial'))).scalar_one()
        codes = (
            await session.execute(
                select(Permission.code)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .where(
                    RolePermission.role_id == role.id,
                    RolePermission.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        assert PermissionCode.FINANCE_TASKS_CREATE.value in codes
        assert PermissionCode.FINANCE_TASKS_CONFIRM.value not in codes
        assert PermissionCode.WORKFLOW_SALES_TRANSITION_FINANCIAL.value not in codes
        assert PermissionCode.PAYMENTS_CREATE.value not in codes


@pytest.mark.asyncio
async def test_caixa_has_finance_task_confirm():
    async with AsyncSessionLocal() as session:
        await sync_rbac_catalog_async(session)
        await session.commit()
        role = (await session.execute(select(Role).where(Role.code == 'caixa'))).scalar_one()
        codes = (
            await session.execute(
                select(Permission.code)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .where(
                    RolePermission.role_id == role.id,
                    RolePermission.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        assert PermissionCode.FINANCE_TASKS_VIEW.value in codes
        assert PermissionCode.FINANCE_TASKS_CONFIRM.value in codes
        assert PermissionCode.FINANCE_TASKS_CREATE.value not in codes


@pytest.mark.asyncio
async def test_sales_cashier_handoff_advances_workflow():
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
            wf = await SaleWorkflowService.reserve_from_lot(
                db,
                lot_id=lot.id,
                user_id=comercial.id,
                user_permissions=set(
                    await PermissionService.get_user_permissions(db, comercial)
                ),
                full_name=f'Handoff {sfx}',
                phone='+258841990011',
                email=f'handoff.{sfx}@example.com',
            )
            assert wf.current_state == SaleLotState.RESERVATION

            down = (Decimal(str(lot.price)) * Decimal('0.30')).quantize(Decimal('0.01'))
            task = await FinanceTaskService.create_entrada_handoff(
                db,
                workflow_id=wf.id,
                payload=FinanceTaskCreateHandoff(
                    expected_state=SaleLotState.RESERVATION,
                    contract=ContractCreate(
                        sale_modality='installment',
                        down_payment=down,
                        installment_count=2,
                    ),
                ),
                user_id=comercial.id,
            )
            assert task.task_code.startswith('ENT-')
            assert task.status == 'pending'
            assert task.responsible_department == 'caixa'

            row = (
                await db.execute(
                    select(FinanceTask).where(FinanceTask.id == task.id)
                )
            ).scalar_one()
            assert row.workflow_instance_id == wf.id

            caixa_perms = set(await PermissionService.get_user_permissions(db, caixa))
            result = await FinanceTaskService.confirm(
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

            assert result.task.status == 'completed'
            assert result.advance.workflow.current_state == SaleLotState.ENTRADA_RECEBIDA
            assert result.advance.advanced is True


@pytest.mark.asyncio
async def test_cashier_confirm_entrada_not_blocked_by_queue_delay_penalty():
    """Entrada due_date from contract day must not accrue penalty while in Cashier queue."""
    from datetime import date, timedelta

    from app.models.real_estate import Payment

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
            wf = await SaleWorkflowService.reserve_from_lot(
                db,
                lot_id=lot.id,
                user_id=comercial.id,
                user_permissions=set(
                    await PermissionService.get_user_permissions(db, comercial)
                ),
                full_name=f'Queue delay {sfx}',
                phone='+258841990012',
                email=f'queuedelay.{sfx}@example.com',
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
                        installment_count=2,
                    ),
                ),
                user_id=comercial.id,
            )
            contract = await SaleFinanceHelper.get_contract_by_workflow(db, wf.id)
            entrada = next(
                p
                for p in contract.payments
                if p.deleted_at is None and p.installment_number is None
            )
            entrada.due_date = date.today() - timedelta(days=1)
            await db.flush()

            caixa_perms = set(await PermissionService.get_user_permissions(db, caixa))
            result = await FinanceTaskService.confirm(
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

            paid = (
                await db.execute(select(Payment).where(Payment.id == entrada.id))
            ).scalar_one()
            assert paid.status == 'paid'
            assert result.task.status == 'completed'
            assert result.advance.workflow.current_state == SaleLotState.ENTRADA_RECEBIDA
