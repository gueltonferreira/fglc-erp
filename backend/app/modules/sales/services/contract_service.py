from datetime import UTC, date, datetime
from decimal import Decimal, ROUND_HALF_UP
import calendar
from uuid import UUID
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit_service import AuditService
from app.models.finance_receivables import Receivable
from app.models.real_estate import Client, Contract, Development, Lot, Payment, Reservation
from app.models.workflow import WorkflowInstance
from app.modules.contracts.schemas.contract import (
    ContractCreateRequest,
    ContractDetailResponse,
    ContractListItem,
    ContractUpdate,
)
from app.modules.finance.constants import OPEN_RECEIVABLE_STATUSES
from app.modules.finance.services.calculator import FinanceCalculator
from app.modules.finance.services.receivable_service import ReceivableService
from app.modules.finance.services.reversal_service import ReversalService
from app.modules.sales.schemas.finance_inputs import PaymentReversalRequest
from app.modules.sales.schemas.sale import ContractCreate
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.workflow.definitions.sale_lot_states import SALE_LOT_TERMINAL_STATES, SaleLotState
from app.modules.workflow.domain.exceptions import WorkflowNotFoundError, WorkflowRuleViolationError
from app.modules.workflow.domain.sale_lot_policy import SaleLotPolicy


class ContractService:
    MAX_INSTALLMENTS = 120
    MIN_INSTALLMENTS = 1

    @staticmethod
    def _add_months(base: date, months: int) -> date:
        year = base.year + (base.month - 1 + months) // 12
        month = (base.month - 1 + months) % 12 + 1
        last_day = calendar.monthrange(year, month)[1]
        return date(year, month, min(base.day, last_day))

    @staticmethod
    def _quantize(value: Decimal) -> Decimal:
        return value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    @staticmethod
    def _active_payments(contract: Contract) -> list[Payment]:
        return [p for p in contract.payments if p.deleted_at is None]

    @staticmethod
    def has_installment_schedule(contract: Contract) -> bool:
        return FinanceCalculator.has_installment_schedule(contract)

    @staticmethod
    def generate_payment_plan(
        *,
        total_amount: Decimal,
        down_payment: Decimal,
        installment_count: int,
        contract_date: date,
        sale_modality: str,
    ) -> list[dict]:
        if sale_modality == 'cash':
            return [
                {
                    'installment_number': 1,
                    'due_date': contract_date,
                    'amount_due': ContractService._quantize(total_amount),
                }
            ]

        plan: list[dict] = []
        if down_payment > 0:
            plan.append(
                {
                    'installment_number': SaleFinanceHelper.DOWN_PAYMENT_INSTALLMENT,
                    'due_date': contract_date,
                    'amount_due': ContractService._quantize(down_payment),
                }
            )

        balance = total_amount - down_payment
        if balance <= 0:
            return plan

        per_installment = ContractService._quantize(balance / Decimal(installment_count))
        allocated = Decimal('0')
        for index in range(1, installment_count + 1):
            due_date = ContractService._add_months(contract_date, index)
            if index == installment_count:
                amount = ContractService._quantize(balance - allocated)
            else:
                amount = per_installment
                allocated += amount
            plan.append(
                {
                    'installment_number': index,
                    'due_date': due_date,
                    'amount_due': amount,
                }
            )
        return plan

    ALLOWED_STANDALONE_CONTRACT_STATES = frozenset({SaleLotState.RESERVATION})

    @staticmethod
    async def create_for_workflow(
        db: AsyncSession,
        workflow: WorkflowInstance,
        data: ContractCreate,
        *,
        seller_id: UUID | None,
    ) -> Contract:
        from app.platform.invariants.compat import run_or_workflow
        from app.platform.invariants.context import InvariantContext
        from app.platform.invariants.engine import InvariantEngine
        from app.platform.invariants.operations import InvariantOperation

        if workflow.current_state in SALE_LOT_TERMINAL_STATES:
            raise WorkflowRuleViolationError('Não é possível criar contrato em venda terminal')
        if not workflow.client_id or not workflow.lot_id:
            raise WorkflowRuleViolationError('Cliente e lote devem estar associados à venda')
        existing = await SaleFinanceHelper.get_contract_by_workflow(db, workflow.id)
        if existing:
            raise WorkflowRuleViolationError('Já existe contrato para esta venda')
        if workflow.current_state not in ContractService.ALLOWED_STANDALONE_CONTRACT_STATES:
            raise WorkflowRuleViolationError(
                'Contrato só pode ser criado directamente na fase de Reserva'
            )

        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.CONTRACT_CREATE,
                InvariantContext(
                    lot_id=workflow.lot_id,
                    client_id=workflow.client_id,
                    workflow_id=workflow.id,
                    user_id=seller_id,
                    extras={'allow_sold_lot': False},
                ),
            )
        )

        lot = await db.get(Lot, workflow.lot_id)
        if not lot or lot.deleted_at is not None:
            raise WorkflowRuleViolationError('Lote não encontrado')

        from app.modules.sales.services.deal_price_service import DealPriceService

        total_amount = ContractService._quantize(Decimal(str(data.total_amount))) if data.total_amount is not None else None
        if total_amount is None and workflow is not None:
            total_amount = DealPriceService.get_deal_price(workflow)
        if total_amount is None:
            total_amount = ContractService._quantize(Decimal(str(lot.price)))
        down_payment = ContractService._quantize(Decimal(str(data.down_payment)))
        installment_count = data.installment_count

        lot_price = ContractService._quantize(Decimal(str(lot.price)))
        if DealPriceService.significant_deviation_from_lot(lot_price, total_amount):
            if not getattr(data, 'confirm_significant_deviation', False):
                raise WorkflowRuleViolationError(
                    'O preço do negócio difere mais de 20% do preço do lote. '
                    'Confirme explicitamente a alteração (confirm_significant_deviation=true).'
                )

        if data.sale_modality == 'cash':
            down_payment = total_amount
            installment_count = 1
        else:
            if down_payment <= 0:
                raise WorkflowRuleViolationError('Entrada deve ser maior que zero em venda parcelada')
            if down_payment >= total_amount:
                raise WorkflowRuleViolationError('Entrada deve ser inferior ao valor total')
            if not ContractService.MIN_INSTALLMENTS <= installment_count <= ContractService.MAX_INSTALLMENTS:
                raise WorkflowRuleViolationError('Número de prestações deve ser entre 1 e 6')

        contract_date = data.contract_date or date.today()
        contract = Contract(
            contract_number=await SaleFinanceHelper.next_contract_number(db),
            client_id=workflow.client_id,
            lot_id=workflow.lot_id,
            seller_id=seller_id,
            contract_date=contract_date,
            total_amount=total_amount,
            down_payment=down_payment,
            installment_count=installment_count,
            sale_modality=data.sale_modality,
            status='draft',
            workflow_instance_id=workflow.id,
            notes=data.notes,
        )
        db.add(contract)
        await db.flush()

        # Fonte de verdade do preço = Negócio (workflow.context_json)
        from app.modules.sales.services.deal_price_service import DealPriceService
        from app.models.user import User as UserModel

        actor = await db.get(UserModel, seller_id) if seller_id else None
        if actor is not None:
            DealPriceService.write_deal_price_to_workflow(
                workflow,
                amount=total_amount,
                down_payment=down_payment,
                reason='Definição inicial do preço do negócio',
                user=actor,
                role_code=None,
                contract_id=contract.id,
                previous_amount=None,
                previous_down_payment=None,
                administrative=False,
            )
        else:
            from datetime import UTC, datetime
            from sqlalchemy.orm.attributes import flag_modified

            now = datetime.now(UTC)
            ctx = dict(workflow.context_json or {})
            ctx['deal_price'] = {
                'amount': str(total_amount),
                'down_payment': str(down_payment),
                'version': 1,
                'updated_at': now.isoformat(),
            }
            ctx['deal_price_history'] = [
                {
                    'version': 1,
                    'previous_amount': None,
                    'new_amount': str(total_amount),
                    'previous_down_payment': None,
                    'new_down_payment': str(down_payment),
                    'user_id': None,
                    'user_email': None,
                    'role': None,
                    'changed_at': now.isoformat(),
                    'reason': 'Definição inicial do preço do negócio',
                    'workflow_step': workflow.current_state,
                    'workflow_instance_id': str(workflow.id),
                    'contract_id': str(contract.id),
                }
            ]
            workflow.context_json = ctx
            flag_modified(workflow, 'context_json')

        workflow.contract_id = contract.id

        plan = ContractService.generate_payment_plan(
            total_amount=total_amount,
            down_payment=down_payment,
            installment_count=installment_count,
            contract_date=contract_date,
            sale_modality=data.sale_modality,
        )
        # Na reserva regista apenas a entrada; prestações são geradas na fase payment_plan.
        plan_items = plan if data.sale_modality == 'cash' else [plan[0]]
        for item in plan_items:
            amount = ContractService._quantize(Decimal(str(item['amount_due'])))
            payment = Payment(
                contract_id=contract.id,
                payment_number=await SaleFinanceHelper.next_payment_number(db),
                installment_number=item['installment_number'],
                due_date=item['due_date'],
                original_amount=amount,
                amount_due=amount,
                current_balance=amount,
                status='pending',
                sort_order=item.get('sort_order', 0),
                notes=item.get('notes'),
            )
            db.add(payment)
            # Garante que o pagamento recém-criado fica visível para a geração
            # do próximo `payment_number` dentro do mesmo contrato.
            await db.flush()

        await db.flush()
        await db.refresh(contract, attribute_names=['payments'])
        await AuditService.log(
            db,
            user_id=seller_id,
            action='contract.create',
            entity_name='contract',
            entity_id=contract.id,
            new_values={
                'contract_number': contract.contract_number,
                'workflow_instance_id': str(workflow.id),
                'total_amount': str(total_amount),
                'sale_modality': data.sale_modality,
            },
        )
        await ContractService.ensure_contract_pdf(db, contract, user_id=seller_id)
        return contract

    @staticmethod
    async def ensure_payment_plan(db: AsyncSession, contract: Contract) -> list[Payment]:
        """Gera prestações mensais após formalização do contrato. Operação idempotente."""
        if contract.sale_modality == 'cash':
            return []

        if ContractService.has_installment_schedule(contract):
            return []

        plan = ContractService.generate_payment_plan(
            total_amount=Decimal(str(contract.total_amount)),
            down_payment=Decimal(str(contract.down_payment)),
            installment_count=contract.installment_count,
            contract_date=contract.contract_date,
            sale_modality=contract.sale_modality,
        )

        created: list[Payment] = []
        for item in plan:
            if item['installment_number'] is None:
                continue
            amount = ContractService._quantize(Decimal(str(item['amount_due'])))
            payment = Payment(
                contract_id=contract.id,
                payment_number=await SaleFinanceHelper.next_payment_number(db),
                installment_number=item['installment_number'],
                due_date=item['due_date'],
                original_amount=amount,
                amount_due=amount,
                current_balance=amount,
                status='pending',
                sort_order=item.get('sort_order', item['installment_number'] or 0),
            )
            db.add(payment)
            await db.flush()
            created.append(payment)

        if not created:
            raise WorkflowRuleViolationError('Não foi possível gerar o plano de pagamentos')

        await db.refresh(contract, attribute_names=['payments'])
        await AuditService.log(
            db,
            user_id=None,
            action='contract.payment_plan',
            entity_name='contract',
            entity_id=contract.id,
            new_values={
                'installments_created': len(created),
                'installment_count': contract.installment_count,
            },
        )
        return created

    @staticmethod
    async def sign_contract(db: AsyncSession, contract: Contract) -> None:
        if contract.status == 'signed':
            return
        now = datetime.now(UTC)
        contract.status = 'signed'
        contract.signed_at = now
        await db.flush()

    @staticmethod
    async def activate_contract(db: AsyncSession, contract: Contract) -> None:
        if contract.status in {'active', 'paid_off'}:
            return
        contract.status = 'active'
        await db.flush()

    @staticmethod
    async def mark_paid_off(db: AsyncSession, contract: Contract) -> None:
        contract.status = 'paid_off'
        await db.flush()

    @staticmethod
    async def rollback_payments_for_cancel(
        db: AsyncSession,
        contract: Contract,
        *,
        user_id: UUID | None,
        reason: str,
    ) -> list[Payment]:
        """Reverse paid/partial payments before contract cancellation."""
        reversed_payments: list[Payment] = []
        contract = await SaleFinanceHelper.get_contract_with_payments(db, contract.id)
        if not contract:
            return reversed_payments
        for payment in contract.payments or []:
            if payment.deleted_at is None and payment.status in {'paid', 'partial'}:
                reversed_payments.append(
                    await ReversalService.reverse_payment(
                        db,
                        payment.id,
                        PaymentReversalRequest(reason=reason),
                        user_id=user_id,
                    )
                )
        return reversed_payments

    @staticmethod
    async def cancel_contract(db: AsyncSession, contract: Contract) -> None:
        if contract.status == 'cancelled':
            return
        now = datetime.now(UTC)
        contract.status = 'cancelled'
        contract.cancelled_at = now
        for payment in contract.payments:
            if payment.deleted_at is None and payment.status not in {'cancelled', 'refunded'}:
                payment.status = 'cancelled'
        open_receivables = (
            await db.execute(
                select(Receivable).where(
                    Receivable.contract_id == contract.id,
                    Receivable.deleted_at.is_(None),
                    Receivable.status.in_(tuple(OPEN_RECEIVABLE_STATUSES)),
                )
            )
        ).scalars().all()
        for receivable in open_receivables:
            receivable.status = 'settled'
            receivable.settled_at = now
            receivable.principal_balance = Decimal('0')
            receivable.interest_balance = Decimal('0')
            receivable.penalty_balance = Decimal('0')
        await db.flush()

    @staticmethod
    async def get_by_id(db: AsyncSession, contract_id: UUID) -> Contract | None:
        result = await db.execute(
            select(Contract)
            .options(
                selectinload(Contract.payments),
                selectinload(Contract.client),
                selectinload(Contract.lot),
                selectinload(Contract.seller),
            )
            .where(Contract.id == contract_id, Contract.deleted_at.is_(None))
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def list_contracts(
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 50,
        status: str | None = None,
        search: str | None = None,
        seller_id: UUID | None = None,
    ) -> tuple[list[ContractListItem], int]:
        query = (
            select(Contract)
            .options(
                selectinload(Contract.payments),
                selectinload(Contract.client),
                selectinload(Contract.lot),
            )
            .where(Contract.deleted_at.is_(None))
            .order_by(Contract.created_at.desc())
        )
        if seller_id:
            query = query.where(Contract.seller_id == seller_id)
        if status:
            query = query.where(Contract.status == status)
        if search:
            term = f'%{search.strip()}%'
            query = (
                query.outerjoin(Client, Client.id == Contract.client_id)
                .outerjoin(Lot, Lot.id == Contract.lot_id)
                .where(
                    Contract.contract_number.ilike(term)
                    | Client.full_name.ilike(term)
                    | Lot.lot_number.ilike(term)
                )
            )

        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar_one()
        result = await db.execute(query.offset(skip).limit(limit))
        contracts = result.scalars().unique().all()

        workflow_ids = [c.workflow_instance_id for c in contracts if c.workflow_instance_id]
        workflows: dict[UUID, WorkflowInstance] = {}
        if workflow_ids:
            wf_result = await db.execute(
                select(WorkflowInstance).where(WorkflowInstance.id.in_(workflow_ids))
            )
            workflows = {w.id: w for w in wf_result.scalars().all()}

        items: list[ContractListItem] = []
        for contract in contracts:
            development_name = None
            if contract.lot:
                dev = await db.get(Development, contract.lot.development_id)
                development_name = dev.name if dev else None
            total_paid = SaleFinanceHelper.total_paid(contract)
            workflow = (
                workflows.get(contract.workflow_instance_id)
                if contract.workflow_instance_id
                else None
            )
            items.append(
                ContractListItem(
                    id=contract.id,
                    contract_number=contract.contract_number,
                    status=contract.status,
                    sale_modality=contract.sale_modality,
                    contract_date=contract.contract_date,
                    client_id=contract.client_id,
                    client_name=contract.client.full_name if contract.client else None,
                    lot_id=contract.lot_id,
                    lot_number=contract.lot.lot_number if contract.lot else None,
                    development_name=development_name,
                    workflow_instance_id=contract.workflow_instance_id,
                    workflow_reference_number=workflow.reference_number if workflow else None,
                    total_amount=contract.total_amount,
                    total_paid=total_paid,
                    balance=max(contract.total_amount - total_paid, Decimal('0')),
                    created_at=contract.created_at,
                    updated_at=contract.updated_at,
                )
            )
        return items, total

    @staticmethod
    async def get_detail(db: AsyncSession, contract_id: UUID) -> ContractDetailResponse:
        from app.modules.sales.services.sale_service import SaleService

        contract = await ContractService.get_by_id(db, contract_id)
        if not contract:
            raise WorkflowNotFoundError('Contrato não encontrado')
        workflow = None
        development_name = None
        if contract.workflow_instance_id:
            workflow = await db.get(WorkflowInstance, contract.workflow_instance_id)
        if contract.lot:
            dev = await db.get(Development, contract.lot.development_id)
            development_name = dev.name if dev else None
        base = SaleService._contract_to_response(contract)
        return ContractDetailResponse(
            **base.model_dump(),
            notes=contract.notes,
            cancelled_at=contract.cancelled_at,
            client_name=contract.client.full_name if contract.client else None,
            lot_number=contract.lot.lot_number if contract.lot else None,
            development_name=development_name,
            workflow_reference_number=workflow.reference_number if workflow else None,
            seller_name=contract.seller.full_name if contract.seller else None,
            summary=SaleService._build_summary(contract),
        )

    @staticmethod
    async def create_from_request(
        db: AsyncSession,
        data: ContractCreateRequest,
        *,
        seller_id: UUID | None,
    ) -> Contract:
        payload = ContractCreate(
            sale_modality=data.sale_modality,
            down_payment=data.down_payment,
            installment_count=data.installment_count,
            total_amount=data.total_amount,
            contract_date=data.contract_date,
            notes=data.notes,
            confirm_significant_deviation=getattr(
                data, 'confirm_significant_deviation', False
            ),
        )
        if data.workflow_instance_id:
            workflow = await db.get(WorkflowInstance, data.workflow_instance_id)
            if not workflow or workflow.deleted_at is not None:
                raise WorkflowNotFoundError('Negócio não encontrado')
            return await ContractService.create_for_workflow(
                db, workflow, payload, seller_id=seller_id
            )

        reservation = await db.get(Reservation, data.reservation_id)
        if not reservation or reservation.deleted_at is not None:
            raise WorkflowNotFoundError('Reserva não encontrada')
        if reservation.status != 'active':
            raise WorkflowRuleViolationError('Reserva não está activa')
        if not reservation.workflow_instance_id:
            raise WorkflowRuleViolationError(
                'A reserva não tem negócio associado — associe um negócio antes de criar o contrato'
            )
        workflow = await db.get(WorkflowInstance, reservation.workflow_instance_id)
        if not workflow or workflow.deleted_at is not None:
            raise WorkflowNotFoundError('Negócio associado à reserva não encontrado')
        return await ContractService.create_for_workflow(
            db, workflow, payload, seller_id=seller_id
        )

    @staticmethod
    async def update_contract(
        db: AsyncSession,
        contract: Contract,
        data: ContractUpdate,
        *,
        user_id: UUID | None,
    ) -> Contract:
        if contract.status == 'cancelled':
            raise WorkflowRuleViolationError('Contrato cancelado não pode ser editado')
        updates = data.model_dump(exclude_unset=True)
        if not updates:
            return contract
        allowed = {'notes', 'contract_date'}
        if contract.status != 'draft':
            disallowed = set(updates) - allowed
            if disallowed:
                raise WorkflowRuleViolationError(
                    'Apenas notas e data podem ser editadas após rascunho'
                )
        for field, value in updates.items():
            setattr(contract, field, value)
        await db.flush()
        await AuditService.log(
            db,
            user_id=user_id,
            action='contract.update',
            entity_name='contract',
            entity_id=contract.id,
            new_values={k: str(v) for k, v in updates.items()},
        )
        return contract

    @staticmethod
    async def sign(db: AsyncSession, contract: Contract, *, user_id: UUID | None) -> Contract:
        SaleLotPolicy.assert_workflow_managed_contract(contract, action='Assinatura')
        if contract.status != 'draft':
            raise WorkflowRuleViolationError('Apenas contratos em rascunho podem ser assinados')
        await ContractService.sign_contract(db, contract)
        await AuditService.log(
            db,
            user_id=user_id,
            action='contract.sign',
            entity_name='contract',
            entity_id=contract.id,
            new_values={'status': 'signed'},
        )
        return contract

    @staticmethod
    async def activate(db: AsyncSession, contract: Contract, *, user_id: UUID | None) -> Contract:
        SaleLotPolicy.assert_workflow_managed_contract(contract, action='Activação')
        if contract.status not in {'signed', 'draft'}:
            raise WorkflowRuleViolationError(
                'Contrato deve estar assinado ou em rascunho para activação'
            )
        if contract.status == 'draft':
            await ContractService.sign_contract(db, contract)
        await ContractService.activate_contract(db, contract)
        await AuditService.log(
            db,
            user_id=user_id,
            action='contract.activate',
            entity_name='contract',
            entity_id=contract.id,
            new_values={'status': 'active'},
        )
        return contract

    @staticmethod
    async def complete(db: AsyncSession, contract: Contract, *, user_id: UUID | None) -> Contract:
        SaleLotPolicy.assert_workflow_managed_contract(contract, action='Conclusão')
        if contract.status not in {'active', 'signed'}:
            raise WorkflowRuleViolationError(
                'Contrato deve estar activo ou assinado para conclusão'
            )
        if not SaleFinanceHelper.is_fully_paid(contract):
            raise WorkflowRuleViolationError(
                'Contrato não pode ser concluído — pagamentos pendentes'
            )
        await ContractService.mark_paid_off(db, contract)
        await AuditService.log(
            db,
            user_id=user_id,
            action='contract.complete',
            entity_name='contract',
            entity_id=contract.id,
            new_values={'status': 'paid_off'},
        )
        return contract

    @staticmethod
    async def cancel(db: AsyncSession, contract: Contract, *, user_id: UUID | None) -> Contract:
        if contract.status == 'cancelled':
            return contract
        if contract.status == 'paid_off':
            raise WorkflowRuleViolationError('Contrato concluído não pode ser cancelado')
        await ContractService.cancel_contract(db, contract)
        await AuditService.log(
            db,
            user_id=user_id,
            action='contract.cancel',
            entity_name='contract',
            entity_id=contract.id,
            new_values={'status': 'cancelled'},
        )
        return contract

    @staticmethod
    async def ensure_contract_pdf(
        db: AsyncSession,
        contract: Contract,
        *,
        user_id: UUID | None,
    ) -> None:
        """Generate contract PDF on disk + documents row (idempotent)."""
        from pathlib import Path

        from app.core.config import settings
        from app.core.simple_pdf import build_text_pdf
        from app.models.real_estate import Client, Document, Lot

        existing = (
            await db.execute(
                select(Document).where(
                    Document.contract_id == contract.id,
                    Document.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return

        client = await db.get(Client, contract.client_id)
        lot = await db.get(Lot, contract.lot_id)
        lines = [
            f'Contrato: {contract.contract_number}',
            f'Cliente: {client.full_name if client else "—"}',
            f'Lote: {lot.lot_number if lot else "—"}',
            f'Valor total: {contract.total_amount} MT',
            f'Entrada: {contract.down_payment} MT',
            f'Modalidade: {contract.sale_modality}',
            f'Data: {contract.contract_date.isoformat()}',
            f'Estado: {contract.status}',
        ]
        pdf = build_text_pdf('Contrato de Venda — FGLC', lines)
        uploads = Path(settings.upload_dir) / 'contracts'
        uploads.mkdir(parents=True, exist_ok=True)
        file_name = f'{contract.contract_number}.pdf'
        relative = f'contracts/{file_name}'
        (Path(settings.upload_dir) / relative).write_bytes(pdf)

        db.add(
            Document(
                title=f'Contrato {contract.contract_number}',
                document_type='contract',
                file_name=file_name,
                file_path=relative,
                mime_type='application/pdf',
                file_size=len(pdf),
                uploaded_by_id=user_id,
                contract_id=contract.id,
            )
        )
        await db.flush()
        await AuditService.log(
            db,
            user_id=user_id,
            action='contract.pdf_generated',
            entity_name='contract',
            entity_id=contract.id,
            new_values={'file_path': relative},
        )

    @staticmethod
    async def resolve_pdf_file(
        db: AsyncSession,
        contract_id: UUID,
    ) -> tuple['Path', str, str]:
        from pathlib import Path

        from app.core.config import settings
        from app.models.real_estate import Document

        contract = await db.get(Contract, contract_id)
        if not contract or contract.deleted_at is not None:
            raise WorkflowRuleViolationError('Contrato não encontrado')

        doc = (
            await db.execute(
                select(Document).where(
                    Document.contract_id == contract_id,
                    Document.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if doc is None:
            await ContractService.ensure_contract_pdf(db, contract, user_id=None)
            doc = (
                await db.execute(
                    select(Document).where(
                        Document.contract_id == contract_id,
                        Document.deleted_at.is_(None),
                    )
                )
            ).scalar_one_or_none()
        if doc is None:
            raise WorkflowRuleViolationError('PDF do contrato não disponível')

        path = Path(settings.upload_dir) / doc.file_path
        if not path.is_file():
            raise WorkflowRuleViolationError('Ficheiro do contrato não encontrado')
        return path, doc.file_name, doc.mime_type or 'application/pdf'
