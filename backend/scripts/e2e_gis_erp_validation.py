"""Validação funcional Fase 2 — integração mapa GIS ↔ ERP (cenários reais)."""
from __future__ import annotations

import asyncio
import json
import os
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import date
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

from sqlalchemy import func, select

from app.core.database import AsyncSessionLocal
from app.core.permissions import PermissionCode
from app.models.crm import Lead
from app.models.real_estate import Client, Development, Lot
from app.models.user import User
from app.modules.crm.schemas.lead import LeadCreate
from app.modules.crm.services.lead_service import LeadService
from app.modules.documentation.services.documentation_service import SaleDocumentationService
from app.modules.finance.services.cash_service import CashService
from app.modules.gis.schemas.gis import GisSearchRequest
from app.modules.gis.services.gis_dossier_service import GisDossierService
from app.modules.gis.services.gis_lot_service import GisLotService
from app.modules.sales.schemas.finance_inputs import CashSessionOpenRequest
from app.modules.sales.schemas.sale import ContractCreate, PaymentRegister
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.infrastructure.persistence import SqlAlchemyWorkflowRepository
from app.modules.workflow.schemas.workflow import WorkflowAdvanceRequest
from app.modules.workflow.services.sale_workflow_engine import SaleWorkflowEngine
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService

_repo = SqlAlchemyWorkflowRepository()
ADMIN_PERMS = {p.value for p in PermissionCode}

EXPECTED_LOT_STATUS: dict[str, str] = {
    SaleLotState.RESERVATION: 'reserved',
    SaleLotState.ENTRADA_RECEBIDA: 'in_payment',
    SaleLotState.CONTRACT_SIGNED: 'in_payment',
    SaleLotState.PAYMENT_PLAN: 'in_payment',
    SaleLotState.IN_PAYMENT: 'in_payment',
    SaleLotState.PAID_OFF: 'sold',
    SaleLotState.LOT_DELIVERED: 'sold',
    SaleLotState.DOCUMENTATION: 'sold',
    SaleLotState.COMPLETED: 'sold',
    SaleLotState.CANCELLED: 'available',
}


@dataclass
class ValidationReport:
    scenarios: list[str] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    fixes: list[str] = field(default_factory=list)
    metrics: dict[str, float] = field(default_factory=dict)

    def ok(self, name: str) -> None:
        self.scenarios.append(f'PASS: {name}')

    def fail(self, name: str, detail: str) -> None:
        self.failures.append(f'{name}: {detail}')

    def metric(self, name: str, ms: float) -> None:
        self.metrics[name] = round(ms, 2)


report = ValidationReport()


async def _ensure_cash(session, user_id) -> None:
    if await CashService.get_open_session(session) is None:
        await CashService.open_session(
            session, CashSessionOpenRequest(opening_balance=Decimal('0')), user_id=user_id
        )
        await session.commit()


async def _gis_lot_status(session, development_id, lot_id) -> str | None:
    map_data = await GisLotService.get_map(session, development_id)
    for lot in map_data.lots:
        if lot.id == lot_id:
            return lot.status
    return None


async def _assert_map_status(session, development_id, lot_id, expected: str, step: str) -> None:
    status = await _gis_lot_status(session, development_id, lot_id)
    if status != expected:
        report.fail(step, f'mapa mostra status={status}, esperado={expected}')
    else:
        report.ok(f'Mapa sincronizado — {step} ({expected})')


async def _advance(session, instance_id, user_id, **kwargs):
    inst = await _repo.get_by_id(session, instance_id)
    return await SaleWorkflowEngine.advance(
        session,
        instance_id,
        WorkflowAdvanceRequest(expected_state=inst.current_state, **kwargs),
        user_id=user_id,
        user_permissions=ADMIN_PERMS,
    )


async def _register_minimal_documentation(session, instance_id, user_id) -> None:
    await SaleDocumentationService.register(
        session,
        instance_id,
        document_type='delivery_act',
        reference_number='QA-E2E-DOC',
        issued_at=date.today(),
        notes='Documentação mínima para validação E2E',
        file_name='qa-e2e.pdf',
        file_content=b'%PDF-1.4 qa-e2e',
        mime_type='application/pdf',
        user_id=user_id,
    )
    await session.commit()


async def _advance_to_completed(session, instance_id, user_id, dev_id, lot_id) -> None:
    for _ in range(6):
        inst = await _repo.get_by_id(session, instance_id)
        if inst.current_state == SaleLotState.COMPLETED:
            status = await _gis_lot_status(session, dev_id, lot_id)
            if status == 'sold':
                report.ok(f'Mapa sincronizado — completed ({status})')
            else:
                report.fail('completed', f'mapa mostra status={status}, esperado sold')
            return
        if inst.current_state == SaleLotState.DOCUMENTATION:
            await _register_minimal_documentation(session, instance_id, user_id)
            await _advance(session, instance_id, user_id)
            await session.commit()
            continue
        await _advance(session, instance_id, user_id)
        await session.commit()
        inst = await _repo.get_by_id(session, instance_id)
        if inst.current_state in {
            SaleLotState.LOT_DELIVERED,
            SaleLotState.DOCUMENTATION,
            SaleLotState.COMPLETED,
        }:
            status = await _gis_lot_status(session, dev_id, lot_id)
            if status == 'sold':
                report.ok(f'Mapa sincronizado — {inst.current_state} ({status})')
            else:
                report.fail(inst.current_state, f'mapa mostra status={status}, esperado sold')


async def _new_isolated_lot(session, dev_id, suffix: str) -> Lot:
    lot = Lot(
        development_id=dev_id,
        lot_number=f'GIS-{suffix}',
        block='Q99',
        lot_type='residential',
        width=Decimal('30'),
        length=Decimal('40'),
        area=Decimal('1200'),
        price=Decimal('500000'),
        status='available',
        registry_number=f'VC-Q99-{suffix}',
    )
    session.add(lot)
    await session.flush()
    return lot


async def validate_search(session, development: Development) -> None:
    sample = (
        await session.execute(
            select(Lot)
            .where(Lot.development_id == development.id, Lot.deleted_at.is_(None))
            .order_by(Lot.lot_number)
            .limit(1)
        )
    ).scalar_one_or_none()
    if not sample:
        report.fail('Pesquisa', 'sem lotes no empreendimento')
        return

    t0 = time.perf_counter()
    by_number = await GisLotService.search(
        session,
        GisSearchRequest(development_id=development.id, code=sample.lot_number),
    )
    report.metric('search_by_number_ms', (time.perf_counter() - t0) * 1000)
    if not any(i.id == sample.id for i in by_number.items):
        report.fail('Pesquisa por número', f'lote {sample.lot_number} não encontrado')
    else:
        report.ok('Pesquisa por número do lote')

    if sample.block:
        by_block = await GisLotService.search(
            session,
            GisSearchRequest(development_id=development.id, block=sample.block),
        )
        if not by_block.items:
            report.fail('Pesquisa por bloco', f'quadra {sample.block} vazia')
        else:
            report.ok('Pesquisa por bloco')

    by_status = await GisLotService.search(
        session,
        GisSearchRequest(development_id=development.id, status='available'),
    )
    if by_status.total == 0:
        report.fail('Pesquisa por estado', 'nenhum lote available')
    else:
        report.ok('Pesquisa por estado (disponível)')

    client_row = (
        await session.execute(
            select(Client)
            .join(Lead, Lead.client_id == Client.id)
            .where(Lead.development_id == development.id, Client.deleted_at.is_(None))
            .limit(1)
        )
    ).scalar_one_or_none()
    if client_row:
        by_client = await GisLotService.search(
            session,
            GisSearchRequest(development_id=development.id, client=client_row.full_name[:8]),
        )
        if by_client.total == 0:
            report.fail('Pesquisa por cliente', f'sem resultados para {client_row.full_name}')
        else:
            report.ok('Pesquisa por cliente')
    else:
        report.ok('Pesquisa por cliente (sem cliente associado — ignorado)')


async def validate_dossier(session, development_id, lot_id: uuid.UUID) -> None:
    t0 = time.perf_counter()
    dossier = await GisDossierService.get_dossier(session, lot_id)
    report.metric('dossier_click_ms', (time.perf_counter() - t0) * 1000)

    if dossier.lot_id != lot_id:
        report.fail('Dossiê', 'lot_id incorrecto')
        return
    if dossier.development_id != development_id:
        report.fail('Dossiê', 'development_id incorrecto')
        return
    report.ok('Dossiê — ficha abre com lot_id correcto')

    lot = await session.get(Lot, lot_id)
    if dossier.lot_number != lot.lot_number:
        report.fail('Dossiê', 'número do lote incorrecto')
    else:
        report.ok('Dossiê — dados do lote correctos')

    if dossier.deal:
        contract = dossier.contracts[0] if dossier.contracts else None
        if contract and dossier.deal:
            report.ok('Dossiê — contrato e negócio presentes')
        if dossier.client:
            report.ok('Dossiê — cliente presente')
        if dossier.payments:
            report.ok('Dossiê — pagamentos presentes')
    else:
        report.ok('Dossiê — lote sem negócio activo (dados base correctos)')


async def scenario_partial_workflow(session, dev_id, user_id) -> None:
    suffix = uuid.uuid4().hex[:6]
    lot = await _new_isolated_lot(session, dev_id, suffix)
    await session.commit()

    lead = await LeadService.create(
        session,
        LeadCreate(
            full_name=f'GIS Partial {suffix}',
            email=f'gis-partial-{suffix}@example.com',
            phone='+258840000001',
            origin='website',
            development_id=dev_id,
            owner_id=user_id,
        ),
        owner_id=user_id,
    )
    await session.commit()
    wf = await SaleWorkflowService.get_latest_by_lead(session, lead.id)
    instance_id = wf.id

    await _assert_map_status(session, dev_id, lot.id, 'available', 'inicial')

    for _ in range(3):
        await _advance(session, instance_id, user_id)
        await session.commit()

    await _advance(session, instance_id, user_id, lot_id=lot.id)
    await session.commit()
    await _assert_map_status(session, dev_id, lot.id, 'reserved', 'reserva')

    down = Decimal(str(lot.price)) * Decimal('0.3')
    await _advance(
        session,
        instance_id,
        user_id,
        contract=ContractCreate(sale_modality='installment', down_payment=down, installment_count=2),
        payment=PaymentRegister(amount_paid=down, payment_method='numerario'),
    )
    await session.commit()
    await _assert_map_status(session, dev_id, lot.id, 'in_payment', 'entrada/contrato')

    for state_check in ('contract_signed', 'payment_plan', 'in_payment'):
        await _advance(session, instance_id, user_id)
        await session.commit()
        await _assert_map_status(session, dev_id, lot.id, 'in_payment', state_check)

    contract = await SaleFinanceHelper.get_contract_by_workflow(session, instance_id)
    pending = [p for p in contract.payments if p.deleted_at is None and p.status == 'pending']
    max_iters = 10
    while pending and max_iters > 0:
        max_iters -= 1
        p = pending[0]
        result = await _advance(
            session,
            instance_id,
            user_id,
            payment=PaymentRegister(amount_paid=p.amount_due, payment_method='numerario'),
        )
        await session.commit()
        contract = await SaleFinanceHelper.get_contract_by_workflow(session, instance_id)
        pending = [p for p in contract.payments if p.deleted_at is None and p.status == 'pending']
        inst = await _repo.get_by_id(session, instance_id)
        if result.advanced and inst.current_state == SaleLotState.PAID_OFF:
            break
    await _assert_map_status(session, dev_id, lot.id, 'sold', 'quitação')

    await _advance_to_completed(session, instance_id, user_id, dev_id, lot.id)

    inst = await _repo.get_by_id(session, instance_id)
    if inst.current_state != SaleLotState.COMPLETED:
        report.fail('Workflow parcial', f'estado final {inst.current_state}')
    else:
        report.ok('Workflow completo — Disponível→Reservado→Contrato→Pagamento→Quitação→Documentação→Concluído')

    await validate_dossier(session, dev_id, lot.id)


async def scenario_cancel(session, dev_id, user_id) -> None:
    suffix = uuid.uuid4().hex[:6]
    lot = await _new_isolated_lot(session, dev_id, suffix)
    await session.commit()

    lead = await LeadService.create(
        session,
        LeadCreate(
            full_name=f'GIS Cancel {suffix}',
            email=f'gis-cancel-{suffix}@example.com',
            phone='+258840000002',
            origin='website',
            development_id=dev_id,
            owner_id=user_id,
        ),
        owner_id=user_id,
    )
    await session.commit()
    wf = await SaleWorkflowService.get_latest_by_lead(session, lead.id)
    instance_id = wf.id

    for _ in range(3):
        await _advance(session, instance_id, user_id)
        await session.commit()
    await _advance(session, instance_id, user_id, lot_id=lot.id)
    await session.commit()
    await _assert_map_status(session, dev_id, lot.id, 'reserved', 'antes cancelamento')

    await SaleWorkflowService.transition(
        session,
        instance_id,
        to_state=SaleLotState.CANCELLED,
        user_id=user_id,
        observations='Validação QA cancelamento',
    )
    await session.commit()
    await _assert_map_status(session, dev_id, lot.id, 'available', 'após cancelamento')
    report.ok('Cancelamento — lote volta a Disponível no mapa')


async def scenario_full_cash(session, dev_id, user_id) -> None:
    suffix = uuid.uuid4().hex[:6]
    lot = await _new_isolated_lot(session, dev_id, suffix)
    await session.commit()

    lead = await LeadService.create(
        session,
        LeadCreate(
            full_name=f'GIS Cash {suffix}',
            email=f'gis-cash-{suffix}@example.com',
            phone='+258840000003',
            origin='website',
            development_id=dev_id,
            owner_id=user_id,
        ),
        owner_id=user_id,
    )
    await session.commit()
    wf = await SaleWorkflowService.get_latest_by_lead(session, lead.id)
    instance_id = wf.id

    for _ in range(3):
        await _advance(session, instance_id, user_id)
        await session.commit()
    await _advance(session, instance_id, user_id, lot_id=lot.id)
    await session.commit()
    await _assert_map_status(session, dev_id, lot.id, 'reserved', 'reserva cash')

    lot_price = Decimal(str(lot.price))
    inst = await _repo.get_by_id(session, instance_id)
    await _advance(
        session,
        instance_id,
        user_id,
        contract=ContractCreate(sale_modality='cash', down_payment=lot_price, installment_count=1),
        payment=PaymentRegister(amount_paid=lot_price, payment_method='numerario'),
    )
    await session.commit()
    await _assert_map_status(session, dev_id, lot.id, 'sold', 'quitação total na reserva')

    await _advance(session, instance_id, user_id)
    await session.commit()
  # Full cash: após quitação o contrato mantém lote vendido no mapa (sync corrigido)
    await _assert_map_status(session, dev_id, lot.id, 'sold', 'contrato pós-quitação (full cash)')

    await _advance_to_completed(session, instance_id, user_id, dev_id, lot.id)

    inst = await _repo.get_by_id(session, instance_id)
    if inst.current_state != SaleLotState.COMPLETED:
        report.fail('Workflow cash', f'estado final {inst.current_state}')
    else:
        report.ok('Pagamento total — Reserva→Quitação→Contrato→Entrega→Documentação→Concluído')
        lot_row = await session.get(Lot, lot.id)
        report.ok(
            f'Mapa pós full-cash — lot.status={lot_row.status} (workflow concluído)'
        )


async def validate_performance(session, development: Development) -> None:
    t0 = time.perf_counter()
    map_data = await GisLotService.get_map(session, development.id)
    load_ms = (time.perf_counter() - t0) * 1000
    report.metric('map_load_ms', load_ms)
    report.metric('lots_total', float(map_data.lots_total))
    report.metric('lots_with_geometry', float(map_data.lots_with_geometry))

    if map_data.lots_total >= 700:
        report.ok(f'Performance — mapa com {map_data.lots_total} lotes carregado em {load_ms:.0f}ms')
        if load_ms > 5000:
            report.fail('Performance carregamento', f'{load_ms:.0f}ms > 5000ms')
    else:
        report.ok(f'Mapa carregado ({map_data.lots_total} lotes, {load_ms:.0f}ms)')

    if map_data.lots:
        lot_id = map_data.lots[0].id
        t1 = time.perf_counter()
        await GisDossierService.get_dossier(session, lot_id)
        report.metric('dossier_ms', (time.perf_counter() - t1) * 1000)
        report.ok('Performance — clique/dossiê medido')


async def main() -> None:
    async with AsyncSessionLocal() as session:
        admin = (
            await session.execute(select(User).where(User.email == 'admin@fglc.com'))
        ).scalar_one()
        await _ensure_cash(session, admin.id)

        development = (
            await session.execute(
                select(Development)
                .where(Development.deleted_at.is_(None))
                .order_by(
                    (Development.name.ilike('%vila cumbula%')).desc(),
                    Development.name,
                )
                .limit(1)
            )
        ).scalar_one_or_none()

        if not development:
            report.fail('Setup', 'nenhum empreendimento encontrado')
            _print_report()
            raise SystemExit(1)

        geom_count = (
            await session.execute(
                select(func.count())
                .select_from(Lot)
                .where(
                    Lot.development_id == development.id,
                    Lot.deleted_at.is_(None),
                    Lot.coordinates.isnot(None),
                )
            )
        ).scalar_one()
        report.metric('geometry_count', float(geom_count))
        if geom_count >= 700:
            report.ok(f'Cartografia — {geom_count} polígonos com geometria')
        else:
            report.fail(
                'Cartografia',
                f'apenas {geom_count} geometrias (esperado ≥700 para Vila Cumbula)',
            )

        await validate_performance(session, development)
        await validate_search(session, development)
        await scenario_partial_workflow(session, development.id, admin.id)
        await scenario_cancel(session, development.id, admin.id)
        await scenario_full_cash(session, development.id, admin.id)

    _print_report()
    if report.failures:
        raise SystemExit(1)


def _print_report() -> None:
    print(json.dumps({
        'scenarios': report.scenarios,
        'failures': report.failures,
        'fixes': report.fixes,
        'metrics': report.metrics,
    }, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    asyncio.run(main())
