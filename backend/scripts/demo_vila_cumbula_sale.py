"""Demonstração completa da venda num lote real de Vila Cumbula.

Usa a base de produção local (fglc_erp). Não cria módulos novos —
orquestra CRM, workflow, reservas, contratos, pagamentos, recibos,
documentação, GIS (status), dashboard, finance e auditoria.

Uso:
  cd backend && PYTHONPATH=. .venv/bin/python scripts/demo_vila_cumbula_sale.py
"""

from __future__ import annotations

import asyncio
import sys
import time
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, select

from app.core.database import AsyncSessionLocal
from app.core.permissions import PermissionCode
from app.core.simple_pdf import build_text_pdf
from app.models.real_estate import AuditLog, Document, Lot, Receipt
from app.models.user import User
from app.modules.crm.schemas.lead import LeadCreate
from app.modules.crm.services.lead_service import LeadService
from app.modules.documentation.services.documentation_service import SaleDocumentationService
from app.modules.finance.services.cash_service import CashService
from app.modules.finance.services.dashboard_service import FinanceDashboardService
from app.modules.gis.services.gis_lot_service import GisLotService
from app.modules.reservations.services.reservation_service import ReservationService
from app.modules.sales.schemas.finance_inputs import CashSessionOpenRequest
from app.modules.sales.schemas.sale import ContractCreate, PaymentRegister
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.infrastructure.persistence import SqlAlchemyWorkflowRepository
from app.modules.workflow.schemas.workflow import WorkflowAdvanceRequest
from app.modules.workflow.services.sale_workflow_engine import SaleWorkflowEngine
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService
from app.services.dashboard_service import DashboardService

ADMIN_PERMS = {p.value for p in PermissionCode}
_repo = SqlAlchemyWorkflowRepository()

LOT_ID = UUID('13f877b8-18fd-4d06-ab4e-8abce794f260')  # Vila Cumbula Q01-007


async def main() -> None:
    errors: list[str] = []
    results: dict[str, object] = {}

    async with AsyncSessionLocal() as session:
        admin = (await session.execute(select(User).where(User.email == 'admin@fglc.com'))).scalar_one()

        if await CashService.get_open_session(session) is None:
            await CashService.open_session(
                session, CashSessionOpenRequest(opening_balance=Decimal('0')), user_id=admin.id
            )
            await session.commit()

        lot = await session.get(Lot, LOT_ID)
        if not lot or lot.deleted_at is not None:
            raise SystemExit(f'Lote {LOT_ID} não encontrado')
        if lot.status != 'available':
            raise SystemExit(f'Lote {lot.lot_number} não está available (status={lot.status})')

        print('=== DEMO Vila Cumbula — venda completa ===')
        print(f'1. Lote seleccionado: {lot.lot_number} block={lot.block} price={lot.price} MT')

        stats_before = await DashboardService.get_stats(session)
        finance_before = await FinanceDashboardService.get_dashboard(session)
        results['dashboard_before'] = {
            'available': stats_before.lots_available,
            'reserved': stats_before.lots_reserved,
            'in_payment': stats_before.lots_in_payment,
            'sold': stats_before.lots_sold,
            'received': str(stats_before.total_received),
        }
        results['finance_before'] = {
            'contracted': str(finance_before.total_contracted),
            'received': str(finance_before.total_received),
            'outstanding': str(finance_before.total_outstanding),
        }

        # 2-3. Cliente + reserva (GIS path)
        wf = await SaleWorkflowService.reserve_from_lot(
            session,
            lot_id=lot.id,
            user_id=admin.id,
            user_permissions=ADMIN_PERMS,
            full_name=f'Cliente Demo Vila Cumbula {int(time.time()) % 100000}',
            phone='+258841112233',
            email=f'demo.vc.{int(time.time()) % 100000}@example.com',
            notes='Demonstração completa Vila Cumbula Q01-001',
        )
        await session.commit()
        instance_id = wf.id
        print(f'2/3. Cliente + reserva: wf={wf.reference_number} state={wf.current_state}')

        lot = await session.get(Lot, LOT_ID)
        res = await ReservationService._get_active_for_workflow(
            session, await _repo.get_by_id(session, instance_id)
        )
        if lot.status != 'reserved':
            errors.append(f'Lote deveria estar reserved, obteve {lot.status}')
        if not res:
            errors.append('Reserva formal não criada')
        else:
            print(f'4. Documento de reserva: {res.reservation_number}')
            results['reservation'] = res.reservation_number

        docs = await SaleDocumentationService.list_for_workflow(session, instance_id)
        reservation_docs = [d for d in docs if d.document_type == 'reservation']
        if not reservation_docs:
            errors.append('PDF de reserva não registado na documentação')
        else:
            print(f'   PDF gerado: {reservation_docs[0].reference_number} attachments={len(reservation_docs[0].attachments)}')

        async def advance(**kwargs):
            payload = WorkflowAdvanceRequest(
                expected_state=(await _repo.get_by_id(session, instance_id)).current_state,
                **kwargs,
            )
            result = await SaleWorkflowEngine.advance(
                session,
                instance_id,
                payload,
                user_id=admin.id,
                user_permissions=ADMIN_PERMS,
            )
            await session.commit()
            inst = await _repo.get_by_id(session, instance_id)
            print(f'   -> {inst.current_state} advanced={result.advanced} {result.message or ""}')
            return result

        lot_price = Decimal(str(lot.price))
        down = (lot_price * Decimal('0.30')).quantize(Decimal('0.01'))

        # 5-6. Contrato + entrada
        await advance(
            contract=ContractCreate(
                sale_modality='installment',
                down_payment=down,
                installment_count=3,
            ),
            payment=PaymentRegister(amount_paid=down, payment_method='numerario'),
        )
        print(f'5/6. Contrato + entrada ({down} MT)')

        # 7. Plano de pagamentos
        for _ in range(3):
            inst = await _repo.get_by_id(session, instance_id)
            if inst.current_state in {SaleLotState.IN_PAYMENT, SaleLotState.PAID_OFF}:
                break
            await advance()
        print(f'7. Plano de pagamentos activo')

        contract = await SaleFinanceHelper.get_contract_by_workflow(session, instance_id)
        if not contract:
            errors.append('Contrato não criado')
            raise SystemExit(errors)

        pending = [p for p in contract.payments if p.deleted_at is None and p.status == 'pending']
        print(f'8. Prestações pendentes: {len(pending)}')

        # 8-10. Prestações até quitação
        max_iters = 20
        while pending and max_iters > 0:
            max_iters -= 1
            p = pending[0]
            result = await advance(
                payment=PaymentRegister(amount_paid=p.amount_due, payment_method='numerario')
            )
            contract = await SaleFinanceHelper.get_contract_by_workflow(session, instance_id)
            pending = [x for x in contract.payments if x.deleted_at is None and x.status == 'pending']
            if result.advanced and (await _repo.get_by_id(session, instance_id)).current_state == SaleLotState.PAID_OFF:
                break

        inst = await _repo.get_by_id(session, instance_id)
        lot = await session.get(Lot, LOT_ID)
        print(f'10. Quitação: wf={inst.current_state} lot={lot.status}')
        if lot.status != 'sold':
            errors.append(f'11. Lote deveria estar sold após quitação, obteve {lot.status}')
        else:
            print('11. Lote marcado SOLD automaticamente')

        # 9. Recibos + PDFs
        payment_ids = [p.id for p in contract.payments if p.deleted_at is None]
        receipts = (
            await session.execute(
                select(Receipt).where(Receipt.payment_id.in_(payment_ids), Receipt.deleted_at.is_(None))
            )
        ).scalars().all()
        receipt_pdfs = (
            await session.execute(
                select(func.count()).select_from(Document).where(
                    Document.receipt_id.in_([r.id for r in receipts]),
                    Document.deleted_at.is_(None),
                )
            )
        ).scalar_one()
        print(f'9. Recibos emitidos={len(receipts)} PDFs={receipt_pdfs}')
        if not receipts:
            errors.append('Nenhum recibo emitido')
        results['receipts'] = len(receipts)

        # 12. GIS colors (derived from lot.status)
        gis_map = await GisLotService.get_map(session, lot.development_id)
        gis_lot = next((item for item in gis_map.lots if item.id == lot.id), None)
        if not gis_lot or gis_lot.status != 'sold':
            errors.append(f'12. GIS status esperado sold, obteve {gis_lot.status if gis_lot else None}')
        else:
            print(f'12. GIS status={gis_lot.status} (cor SOLD)')

        # Delivery + documentation + completed
        if inst.current_state == SaleLotState.PAID_OFF:
            await advance()
        inst = await _repo.get_by_id(session, instance_id)
        if inst.current_state == SaleLotState.LOT_DELIVERED:
            await advance()
        inst = await _repo.get_by_id(session, instance_id)
        if inst.current_state == SaleLotState.DOCUMENTATION:
            # Já pode haver doc de reserva; garantir auto de entrega
            await SaleDocumentationService.register(
                session,
                instance_id,
                document_type='delivery_act',
                reference_number=f'DEL-{lot.lot_number}',
                issued_at=date.today(),
                notes='Auto de entrega — demo Vila Cumbula',
                file_name='auto-entrega.pdf',
                file_content=build_text_pdf(
                    'Auto de Entrega',
                    [f'Lote {lot.lot_number}', f'Negócio {inst.reference_number}'],
                ),
                mime_type='application/pdf',
                user_id=admin.id,
            )
            await session.commit()
            await advance()

        inst = await _repo.get_by_id(session, instance_id)
        if inst.current_state != SaleLotState.COMPLETED:
            errors.append(f'Estado final esperado completed, obteve {inst.current_state}')
        else:
            print(f'Completo: {inst.reference_number} → completed')

        # 13 Dashboard
        stats_after = await DashboardService.get_stats(session)
        print(
            '13. Dashboard:',
            f"sold {stats_before.lots_sold}->{stats_after.lots_sold}",
            f"received {stats_before.total_received}->{stats_after.total_received}",
        )
        if stats_after.lots_sold < stats_before.lots_sold + 1:
            errors.append('Dashboard lots_sold não incrementou')

        # 14 Finance
        finance_after = await FinanceDashboardService.get_dashboard(session)
        print(
            '14. Finance:',
            f"received {finance_before.total_received}->{finance_after.total_received}",
            f"contracts {finance_before.active_contracts_count}->{finance_after.active_contracts_count}",
        )
        if finance_after.total_received <= finance_before.total_received:
            errors.append('Finance total_received não aumentou')

        # 15 Audit
        audits = (
            await session.execute(
                select(AuditLog).where(
                    AuditLog.entity_id == instance_id,
                    AuditLog.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        print(f'15. Audit trail: {len(audits)} eventos no workflow')
        if len(audits) < 5:
            errors.append(f'Auditoria insuficiente: {len(audits)}')

        results['workflow'] = inst.reference_number
        results['final_state'] = inst.current_state
        results['lot_status'] = lot.status
        results['audits'] = len(audits)

        if errors:
            print('ERRORS:', errors)
            raise SystemExit(1)

        print('DEMO_OK', results)


if __name__ == '__main__':
    asyncio.run(main())
