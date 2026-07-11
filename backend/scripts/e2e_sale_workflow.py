"""Validação E2E do workflow de venda — Lead até Concluído."""
import asyncio
import os
import sys
import time
from decimal import Decimal
from pathlib import Path

# Gate de segurança ANTES de importar ORM (protecção da base principal).
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.e2e_safety import E2ESafetyError, format_safety_summary, require_e2e_safe_from_env

try:
    _E2E_URL = require_e2e_safe_from_env()
except E2ESafetyError as exc:
    print(str(exc), file=sys.stderr)
    raise SystemExit(1) from exc

os.environ['DATABASE_URL'] = _E2E_URL
os.environ['E2E_DATABASE_URL'] = _E2E_URL
print(f'E2E seguro — base: {format_safety_summary(_E2E_URL)}')

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.permissions import PermissionCode
from app.models.real_estate import AuditLog
from app.models.crm import Lead
from app.models.real_estate import Lot, Receipt
from app.models.user import User
from app.modules.crm.schemas.lead import LeadCreate
from app.modules.crm.services.lead_service import LeadService
from app.modules.reservations.services.reservation_service import ReservationService
from app.modules.finance.services.cash_service import CashService
from app.modules.sales.schemas.finance_inputs import CashSessionOpenRequest
from app.modules.sales.schemas.sale import ContractCreate, PaymentRegister
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.infrastructure.persistence import SqlAlchemyWorkflowRepository
from app.modules.workflow.schemas.workflow import WorkflowAdvanceRequest
from app.modules.workflow.services.sale_workflow_engine import SaleWorkflowEngine
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService
from app.services.dashboard_service import DashboardService

_repo = SqlAlchemyWorkflowRepository()
ADMIN_PERMS = {p.value for p in PermissionCode}


async def main() -> None:
    errors: list[str] = []

    async with AsyncSessionLocal() as session:
        admin = (
            await session.execute(select(User).where(User.email == 'admin@fglc.com'))
        ).scalar_one()

        if await CashService.get_open_session(session) is None:
            await CashService.open_session(
                session, CashSessionOpenRequest(opening_balance=Decimal('0')), user_id=admin.id
            )
            await session.commit()

        dev_id = (
            await session.execute(
                select(Lot.development_id)
                .where(Lot.deleted_at.is_(None))
                .limit(1)
            )
        ).scalar_one_or_none()
        if not dev_id:
            from sqlalchemy import text

            dev_id = (
                await session.execute(
                    text('SELECT id FROM developments WHERE deleted_at IS NULL LIMIT 1')
                )
            ).scalar_one()

        suffix = int(time.time()) % 100000
        lot = Lot(
            development_id=dev_id,
            lot_number=f'E2E-{suffix}',
            lot_type='residential',
            area=Decimal('150'),
            price=Decimal('300000'),
            status='available',
        )
        session.add(lot)
        await session.flush()

        lead = await LeadService.create(
            session,
            LeadCreate(
                full_name='Cliente E2E Workflow',
                email=f'e2e-{suffix}@example.com',
                phone='+258840000000',
                origin='website',
                development_id=dev_id,
                owner_id=admin.id,
            ),
            owner_id=admin.id,
        )
        await session.commit()

        wf_resp = await SaleWorkflowService.get_latest_by_lead(session, lead.id)
        if not wf_resp:
            errors.append('Workflow não criado com o lead')
            raise SystemExit(errors)
        instance_id = wf_resp.id
        user_id = admin.id

        print('START', wf_resp.current_state)

        async def advance(**kwargs):
            payload = WorkflowAdvanceRequest(
                expected_state=(await _repo.get_by_id(session, instance_id)).current_state,
                **kwargs,
            )
            result = await SaleWorkflowEngine.advance(
                session,
                instance_id,
                payload,
                user_id=user_id,
                user_permissions=ADMIN_PERMS,
            )
            await session.commit()
            inst = await _repo.get_by_id(session, instance_id)
            if result.advanced:
                print(f"  -> {inst.current_state}")
            else:
                print(f"  .. {result.message} (stay {inst.current_state})")
            return result

        async def check(step: str):
            inst = await _repo.get_by_id(session, instance_id)
            lot_row = await session.get(Lot, lot.id)
            res = await ReservationService._get_active_for_workflow(session, inst)
            contract = await SaleFinanceHelper.get_contract_by_workflow(session, instance_id)
            lead_row = await session.get(Lead, lead.id)

            res_status = res.status if res else 'none'
            print(
                f"CHECK {step}: wf={inst.current_state} lot={lot_row.status} "
                f"res={res_status} contract={contract.status if contract else None} "
                f"lead={lead_row.status}"
            )

            if inst.current_state == SaleLotState.RESERVATION and lot_row.status != 'reserved':
                errors.append(f'{step}: lote deveria estar reserved')
            if inst.current_state in {
                SaleLotState.ENTRADA_RECEBIDA,
                SaleLotState.CONTRACT_SIGNED,
                SaleLotState.PAYMENT_PLAN,
                SaleLotState.IN_PAYMENT,
            } and lot_row.status != 'in_payment':
                errors.append(f'{step}: lote deveria estar in_payment')
            if inst.current_state in {
                SaleLotState.PAID_OFF,
                SaleLotState.LOT_DELIVERED,
                SaleLotState.DOCUMENTATION,
                SaleLotState.COMPLETED,
            } and lot_row.status != 'sold':
                errors.append(f'{step}: lote deveria estar sold')

        # Lead -> visit_scheduled -> visit_completed -> qualified
        for _ in range(3):
            await advance()
            await check('commercial')

        # qualified -> reservation (link lot)
        await advance(lot_id=lot.id)
        await check('reservation')

        lot_price = Decimal(str(lot.price))
        down = lot_price * Decimal('0.3')

        # reservation -> entrada (contract + down payment)
        await advance(
            contract=ContractCreate(
                sale_modality='installment',
                down_payment=down,
                installment_count=2,
            ),
            payment=PaymentRegister(amount_paid=down, payment_method='numerario'),
        )
        await check('entrada')

        # entrada -> contract_signed -> payment_plan -> in_payment
        for _ in range(3):
            await advance()
            await check('contract')

        contract = await SaleFinanceHelper.get_contract_by_workflow(session, instance_id)
        pending = [
            p for p in contract.payments
            if p.deleted_at is None and p.status == 'pending'
        ]
        print(f'Pending payments: {len(pending)}')

        max_iters = 10
        while pending and max_iters > 0:
            max_iters -= 1
            p = pending[0]
            result = await advance(
                payment=PaymentRegister(
                    amount_paid=p.amount_due,
                    payment_method='numerario',
                )
            )
            contract = await SaleFinanceHelper.get_contract_by_workflow(session, instance_id)
            pending = [
                p for p in contract.payments
                if p.deleted_at is None and p.status == 'pending'
            ]
            if result.advanced:
                break

        await check('paid_off')

        # paid_off -> lot_delivered -> documentation -> completed
        inst = await _repo.get_by_id(session, instance_id)
        if inst.current_state == SaleLotState.PAID_OFF:
            await advance()
            await check('delivery_start')

        inst = await _repo.get_by_id(session, instance_id)
        if inst.current_state == SaleLotState.LOT_DELIVERED:
            await advance()
            await check('documentation_start')

        inst = await _repo.get_by_id(session, instance_id)
        if inst.current_state == SaleLotState.DOCUMENTATION:
            from datetime import date

            from app.modules.documentation.services.documentation_service import SaleDocumentationService

            await SaleDocumentationService.register(
                session,
                instance_id,
                document_type='delivery_act',
                reference_number='E2E-DOC',
                issued_at=date.today(),
                notes=None,
                file_name='e2e.pdf',
                file_content=b'%PDF-1.4 e2e',
                mime_type='application/pdf',
                user_id=user_id,
            )
            await session.commit()
            await advance()
            await check('completed')

        inst = await _repo.get_by_id(session, instance_id)
        if inst.current_state != SaleLotState.COMPLETED:
            errors.append(f'Estado final esperado completed, obteve {inst.current_state}')

        audits = (
            await session.execute(
                select(AuditLog).where(
                    AuditLog.entity_id == instance_id,
                    AuditLog.deleted_at.is_(None),
                )
            )
        ).scalars().all()

        if len(audits) < 5:
            errors.append(f'Poucos registos de auditoria: {len(audits)}')

        payment_ids = [p.id for p in contract.payments if p.deleted_at is None]
        receipt_count = (
            await session.execute(
                select(Receipt).where(
                    Receipt.payment_id.in_(payment_ids),
                    Receipt.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        if not receipt_count:
            errors.append('Nenhum recibo emitido')

        await DashboardService.get_stats(session)

        if errors:
            print('ERRORS:', errors)
            raise SystemExit(1)

        print(
            'E2E_COMPLETE_OK',
            inst.reference_number,
            f'audits={len(audits)}',
            f'receipts={len(receipt_count)}',
        )


if __name__ == '__main__':
    asyncio.run(main())
