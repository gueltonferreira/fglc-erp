"""Phase 2 RC1 — sale cancellation with full financial rollback."""

from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.rbac_sync import sync_rbac_catalog_async
from app.models.finance_task import FinanceTask
from app.models.notification import Notification
from app.models.real_estate import Lot, Payment, Receipt, Reservation
from app.models.user import User
from app.modules.finance_tasks.schemas import FinanceTaskConfirmRequest, FinanceTaskCreateHandoff
from app.modules.finance_tasks.services import FinanceTaskService
from app.modules.sales.schemas.finance_inputs import ContractCreate, PaymentRegister
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService
from app.platform.tenancy.context import tenant_context
from app.platform.tenancy.service import ensure_default_tenant, tenant_to_context
from app.services.permission_service import PermissionService


@pytest.mark.asyncio
async def test_sale_cancel_reverses_payment_cancels_receipt_restores_lot():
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
            gerente = (
                await db.execute(select(User).where(User.email == 'gerente@fglc.com'))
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
            gerente_perms = set(await PermissionService.get_user_permissions(db, gerente))

            wf = await SaleWorkflowService.reserve_from_lot(
                db,
                lot_id=lot.id,
                user_id=comercial.id,
                user_permissions=comercial_perms,
                full_name=f'Cancel E2E {sfx}',
                phone='+258841990099',
                email=f'cancel.{sfx}@example.com',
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

            cancelled = await SaleWorkflowService.transition(
                db,
                wf.id,
                to_state=SaleLotState.CANCELLED,
                user_id=gerente.id,
                observations='RC1 Phase 2 cancellation rollback',
                metadata={'actor_id': str(gerente.id)},
            )
            await db.commit()

            assert cancelled.current_state == SaleLotState.CANCELLED

            lot_row = await db.get(Lot, lot.id)
            assert lot_row is not None
            assert lot_row.status == 'available'

            reservation = (
                await db.execute(
                    select(Reservation).where(
                        Reservation.workflow_instance_id == wf.id,
                        Reservation.deleted_at.is_(None),
                    )
                )
            ).scalar_one_or_none()
            assert reservation is not None
            assert reservation.status == 'cancelled'

            entrada = (
                await db.execute(
                    select(Payment).where(
                        Payment.contract_id == task.contract_id,
                        Payment.installment_number.is_(None),
                        Payment.deleted_at.is_(None),
                    )
                )
            ).scalar_one()
            assert entrada.status == 'refunded'
            assert Decimal(str(entrada.amount_paid)) == Decimal('0')

            receipts = (
                await db.execute(
                    select(Receipt).where(
                        Receipt.payment_id == entrada.id,
                        Receipt.deleted_at.is_(None),
                    )
                )
            ).scalars().all()
            assert receipts
            assert all(r.status == 'cancelled' for r in receipts)

            pending_task = (
                await db.execute(select(FinanceTask).where(FinanceTask.id == task.id))
            ).scalar_one()
            assert pending_task.status == 'completed'

            notify_count = (
                await db.execute(
                    select(Notification).where(
                        Notification.entity_id == wf.id,
                        Notification.title == 'Negócio cancelado',
                    )
                )
            ).scalars().all()
            assert notify_count
