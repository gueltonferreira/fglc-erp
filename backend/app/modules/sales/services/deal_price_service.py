"""Preço do negócio — fonte única no Workflow (Negócio); contrato/planos/PDF sincronizam."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.core.audit_service import AuditService
from app.core.permissions import RoleCode
from app.models.finance_receivables import Receivable
from app.models.real_estate import Contract, Document, Lot, Payment, Receipt
from app.models.user import User
from app.models.workflow import WorkflowInstance
from app.modules.finance.constants import OPEN_RECEIVABLE_STATUSES
from app.modules.finance.services.calculator import FinanceCalculator
from app.modules.finance.services.receivable_service import ReceivableService
from app.modules.sales.services.contract_service import ContractService
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.workflow.definitions.sale_lot_states import SALE_LOT_COMMERCIAL_STATES
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError

DEAL_PRICE_KEY = 'deal_price'
DEAL_PRICE_HISTORY_KEY = 'deal_price_history'
ADMIN_PRICE_CHANGE_FLAG = 'has_administrative_price_change'
SIGNIFICANT_DEVIATION_RATIO = Decimal('0.20')


class DealPriceService:
    ADMIN_ROLES = frozenset(
        {
            RoleCode.ADMINISTRADOR,
            RoleCode.DIRETOR,
            RoleCode.PLATFORM_ADMIN,
            RoleCode.ADMINISTRADOR_EMPREENDIMENTO,
        }
    )
    MANAGER_ROLES = frozenset({RoleCode.GERENTE, *ADMIN_ROLES})

    @staticmethod
    def _quantize(value: Decimal) -> Decimal:
        return ContractService._quantize(value)

    @staticmethod
    def _role_code(user: User, role_code: str | None) -> str | None:
        if role_code:
            return str(role_code)
        try:
            from sqlalchemy import inspect as sa_inspect

            state = sa_inspect(user)
            if 'role' in state.unloaded:
                return None
        except Exception:
            # Plain namespace / non-ORM user in unit tests
            pass
        role = getattr(user, 'role', None)
        if role is not None:
            return str(role.code)
        return None

    @staticmethod
    def _ctx(workflow: WorkflowInstance | None) -> dict[str, Any]:
        if workflow is None:
            return {}
        raw = workflow.context_json
        return dict(raw) if isinstance(raw, dict) else {}

    @staticmethod
    def get_deal_price(workflow: WorkflowInstance | None) -> Decimal | None:
        ctx = DealPriceService._ctx(workflow)
        payload = ctx.get(DEAL_PRICE_KEY)
        if not isinstance(payload, dict) or payload.get('amount') is None:
            return None
        return DealPriceService._quantize(Decimal(str(payload['amount'])))

    @staticmethod
    def get_price_version(workflow: WorkflowInstance | None) -> int:
        ctx = DealPriceService._ctx(workflow)
        payload = ctx.get(DEAL_PRICE_KEY)
        if isinstance(payload, dict) and payload.get('version') is not None:
            return int(payload['version'])
        history = ctx.get(DEAL_PRICE_HISTORY_KEY) or []
        return len(history) if isinstance(history, list) else 0

    @staticmethod
    def get_price_history(workflow: WorkflowInstance | None) -> list[dict[str, Any]]:
        ctx = DealPriceService._ctx(workflow)
        history = ctx.get(DEAL_PRICE_HISTORY_KEY) or []
        return list(history) if isinstance(history, list) else []

    @staticmethod
    def has_administrative_price_change(workflow: WorkflowInstance | None) -> bool:
        ctx = DealPriceService._ctx(workflow)
        if bool(ctx.get(ADMIN_PRICE_CHANGE_FLAG)):
            return True
        return len(DealPriceService.get_price_history(workflow)) > 1

    @staticmethod
    def significant_deviation_from_lot(lot_price: Decimal | None, deal_price: Decimal) -> bool:
        if lot_price is None or lot_price <= Decimal('0'):
            return False
        lot = DealPriceService._quantize(Decimal(str(lot_price)))
        deal = DealPriceService._quantize(Decimal(str(deal_price)))
        delta = abs(deal - lot)
        return delta > DealPriceService._quantize(lot * SIGNIFICANT_DEVIATION_RATIO)

    @staticmethod
    def has_first_confirmed_payment(contract: Contract) -> bool:
        """Pagamento confirmado = amount_paid > 0 ou estado paid/partial."""
        if FinanceCalculator.total_paid(contract) > Decimal('0'):
            return True
        for payment in contract.payments:
            if payment.deleted_at is not None:
                continue
            if Decimal(str(payment.amount_paid or 0)) > Decimal('0'):
                return True
            if payment.status in {'paid', 'partial'}:
                return True
        return False

    @staticmethod
    async def has_issued_receipt(db: AsyncSession, contract: Contract) -> bool:
        payment_ids = [p.id for p in contract.payments if p.deleted_at is None]
        if not payment_ids:
            return False
        count = (
            await db.execute(
                select(Receipt.id)
                .where(
                    Receipt.payment_id.in_(payment_ids),
                    Receipt.deleted_at.is_(None),
                    Receipt.status != 'cancelled',
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        return count is not None

    @staticmethod
    def _price_locked_message() -> str:
        return (
            'O preço está bloqueado após o primeiro pagamento confirmado. '
            'Alterações posteriores devem seguir o fluxo de Renegociação.'
        )

    @staticmethod
    async def assert_editable(
        db: AsyncSession,
        contract: Contract,
        *,
        user: User,
        role_code: str | None,
    ) -> WorkflowInstance | None:
        if contract.status == 'cancelled' or contract.deleted_at is not None:
            raise WorkflowRuleViolationError('Contrato cancelado não permite alteração de preço')

        if DealPriceService.has_first_confirmed_payment(contract):
            raise WorkflowRuleViolationError(DealPriceService._price_locked_message())
        if await DealPriceService.has_issued_receipt(db, contract):
            raise WorkflowRuleViolationError(DealPriceService._price_locked_message())

        role = DealPriceService._role_code(user, role_code)
        workflow: WorkflowInstance | None = None
        if contract.workflow_instance_id:
            workflow = await db.get(WorkflowInstance, contract.workflow_instance_id)

        if user.is_superuser or role in DealPriceService.ADMIN_ROLES:
            return workflow

        if role in DealPriceService.MANAGER_ROLES:
            return workflow

        if role == RoleCode.COMERCIAL:
            state = workflow.current_state if workflow else None
            if state is None or state not in SALE_LOT_COMMERCIAL_STATES:
                raise WorkflowRuleViolationError(
                    'Comercial só pode corrigir o preço até à fase de Reserva'
                )
            return workflow

        raise WorkflowRuleViolationError('Sem permissão para corrigir o preço do negócio')

    @staticmethod
    async def can_change_price(
        db: AsyncSession,
        contract: Contract,
        *,
        user: User,
        role_code: str | None,
    ) -> bool:
        try:
            await DealPriceService.assert_editable(db, contract, user=user, role_code=role_code)
            return True
        except WorkflowRuleViolationError:
            return False

    @staticmethod
    def write_deal_price_to_workflow(
        workflow: WorkflowInstance,
        *,
        amount: Decimal,
        down_payment: Decimal | None,
        reason: str,
        user: User,
        role_code: str | None,
        contract_id: UUID | None,
        previous_amount: Decimal | None,
        previous_down_payment: Decimal | None,
        administrative: bool,
    ) -> dict[str, Any]:
        """Actualiza a fonte de verdade no Negócio e devolve o registo de histórico."""
        now = datetime.now(UTC)
        ctx = DealPriceService._ctx(workflow)
        history = list(ctx.get(DEAL_PRICE_HISTORY_KEY) or [])
        version = len(history) + 1
        entry = {
            'version': version,
            'previous_amount': (
                str(DealPriceService._quantize(previous_amount))
                if previous_amount is not None
                else None
            ),
            'new_amount': str(DealPriceService._quantize(amount)),
            'previous_down_payment': (
                str(DealPriceService._quantize(previous_down_payment))
                if previous_down_payment is not None
                else None
            ),
            'new_down_payment': str(DealPriceService._quantize(down_payment))
            if down_payment is not None
            else None,
            'user_id': str(user.id),
            'user_email': user.email,
            'role': DealPriceService._role_code(user, role_code),
            'changed_at': now.isoformat(),
            'reason': reason,
            'workflow_step': workflow.current_state,
            'workflow_instance_id': str(workflow.id),
            'contract_id': str(contract_id) if contract_id else None,
        }
        history.append(entry)
        ctx[DEAL_PRICE_KEY] = {
            'amount': str(DealPriceService._quantize(amount)),
            'down_payment': str(DealPriceService._quantize(down_payment))
            if down_payment is not None
            else None,
            'version': version,
            'updated_at': now.isoformat(),
            'updated_by': str(user.id),
        }
        ctx[DEAL_PRICE_HISTORY_KEY] = history
        if administrative or version > 1:
            ctx[ADMIN_PRICE_CHANGE_FLAG] = True
        workflow.context_json = ctx
        flag_modified(workflow, 'context_json')
        return entry

    @staticmethod
    async def _cancel_pending_plan(db: AsyncSession, contract: Contract) -> None:
        for payment in contract.payments:
            if payment.deleted_at is not None:
                continue
            if payment.status not in {'pending', 'renegotiated'}:
                continue
            payment.status = 'cancelled'
            # Recibos ligados a prestações canceladas sem pagamento: marcar cancelados
            receipts = (
                await db.execute(
                    select(Receipt).where(
                        Receipt.payment_id == payment.id,
                        Receipt.deleted_at.is_(None),
                        Receipt.status != 'cancelled',
                    )
                )
            ).scalars().all()
            for receipt in receipts:
                if Decimal(str(payment.amount_paid or 0)) <= Decimal('0'):
                    receipt.status = 'cancelled'

            receivable = (
                await db.execute(
                    select(Receivable).where(
                        Receivable.payment_id == payment.id,
                        Receivable.deleted_at.is_(None),
                        Receivable.status.in_(tuple(OPEN_RECEIVABLE_STATUSES)),
                    )
                )
            ).scalar_one_or_none()
            if receivable is not None:
                receivable.status = 'settled'
                receivable.settled_at = datetime.now(UTC)
                receivable.principal_balance = Decimal('0')
                receivable.interest_balance = Decimal('0')
                receivable.penalty_balance = Decimal('0')
        await db.flush()

    @staticmethod
    async def _rebuild_plan(
        db: AsyncSession,
        contract: Contract,
        *,
        user_id: UUID | None,
        had_installment_schedule: bool,
    ) -> None:
        plan = ContractService.generate_payment_plan(
            total_amount=Decimal(str(contract.total_amount)),
            down_payment=Decimal(str(contract.down_payment)),
            installment_count=contract.installment_count,
            contract_date=contract.contract_date,
            sale_modality=contract.sale_modality,
        )
        if contract.sale_modality == 'cash' or had_installment_schedule:
            items = plan
        else:
            items = [plan[0]] if plan else []

        for item in items:
            amount = DealPriceService._quantize(Decimal(str(item['amount_due'])))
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
            await db.flush()
            await ReceivableService.sync_for_payment(db, contract, payment)

        await ReceivableService.log_event(
            db,
            contract_id=contract.id,
            event_type='plan_updated',
            user_id=user_id,
            metadata={'reason': 'deal_price_change', 'installments': len(items)},
        )

    @staticmethod
    async def _regenerate_pdf(db: AsyncSession, contract: Contract, *, user_id: UUID | None) -> None:
        docs = (
            await db.execute(
                select(Document).where(
                    Document.contract_id == contract.id,
                    Document.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        now = datetime.now(UTC)
        for doc in docs:
            doc.deleted_at = now
        await db.flush()
        await ContractService.ensure_contract_pdf(db, contract, user_id=user_id)

    @staticmethod
    async def _sync_downstream(
        db: AsyncSession,
        contract: Contract,
        *,
        new_total: Decimal,
        user_id: UUID | None,
        had_installment_schedule: bool,
    ) -> None:
        """Contrato já actualizado — sincroniza plano, receivables, settlement e PDF."""
        await DealPriceService._rebuild_plan(
            db,
            contract,
            user_id=user_id,
            had_installment_schedule=had_installment_schedule,
        )

        from app.models.settlement import SettlementObligation

        settlements = (
            await db.execute(
                select(SettlementObligation).where(
                    SettlementObligation.contract_id == contract.id,
                    SettlementObligation.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        for settlement in settlements:
            settlement.sale_value = new_total

        # Actualizar expected_amount de tarefas financeiras pendentes (Caixa)
        from app.models.finance_task import FinanceTask

        tasks = (
            await db.execute(
                select(FinanceTask).where(
                    FinanceTask.contract_id == contract.id,
                    FinanceTask.status == 'pending',
                )
            )
        ).scalars().all()
        for task in tasks:
            if contract.sale_modality == 'cash':
                task.expected_amount = new_total
            else:
                task.expected_amount = Decimal(str(contract.down_payment))

        await DealPriceService._regenerate_pdf(db, contract, user_id=user_id)

    @staticmethod
    async def change_deal_price(
        db: AsyncSession,
        contract: Contract,
        *,
        new_total_amount: Decimal,
        reason: str,
        user: User,
        role_code: str | None,
        down_payment: Decimal | None = None,
        confirm_significant_deviation: bool = False,
    ) -> Contract:
        reason = (reason or '').strip()
        if len(reason) < 3:
            raise WorkflowRuleViolationError('Indique o motivo da correção (mín. 3 caracteres)')

        new_total = DealPriceService._quantize(Decimal(str(new_total_amount)))
        if new_total <= Decimal('0'):
            raise WorkflowRuleViolationError('O preço do negócio deve ser maior que zero')

        workflow = await DealPriceService.assert_editable(
            db, contract, user=user, role_code=role_code
        )
        if workflow is None:
            raise WorkflowRuleViolationError(
                'Correcção de preço exige um negócio (workflow) associado — fonte única de verdade'
            )

        refreshed = await SaleFinanceHelper.get_contract_with_payments(db, contract.id)
        if refreshed is None:
            raise WorkflowRuleViolationError('Contrato não encontrado')
        contract = refreshed

        lot = await db.get(Lot, contract.lot_id) if contract.lot_id else None
        lot_price = DealPriceService._quantize(Decimal(str(lot.price))) if lot else None
        if DealPriceService.significant_deviation_from_lot(lot_price, new_total):
            if not confirm_significant_deviation:
                raise WorkflowRuleViolationError(
                    'O preço do negócio difere mais de 20% do preço do lote. '
                    'Confirme explicitamente a alteração (confirm_significant_deviation=true).'
                )

        old_total = DealPriceService.get_deal_price(workflow)
        if old_total is None:
            old_total = DealPriceService._quantize(Decimal(str(contract.total_amount)))
        old_down = DealPriceService._quantize(Decimal(str(contract.down_payment)))
        if new_total == old_total and down_payment is None:
            return contract

        if down_payment is not None:
            new_down = DealPriceService._quantize(Decimal(str(down_payment)))
        elif contract.sale_modality == 'cash':
            new_down = new_total
        elif old_total > Decimal('0'):
            new_down = DealPriceService._quantize(old_down * (new_total / old_total))
        else:
            new_down = Decimal('0')

        if contract.sale_modality == 'cash':
            new_down = new_total
        else:
            if new_down <= Decimal('0'):
                raise WorkflowRuleViolationError('Entrada deve ser maior que zero em venda parcelada')
            if new_down >= new_total:
                raise WorkflowRuleViolationError('Entrada deve ser inferior ao valor total')

        had_schedule = ContractService.has_installment_schedule(contract)
        await DealPriceService._cancel_pending_plan(db, contract)

        # 1) Fonte de verdade = Negócio
        history_entry = DealPriceService.write_deal_price_to_workflow(
            workflow,
            amount=new_total,
            down_payment=new_down,
            reason=reason,
            user=user,
            role_code=role_code,
            contract_id=contract.id,
            previous_amount=old_total,
            previous_down_payment=old_down,
            administrative=True,
        )

        # 2) Sincronizar contrato
        contract.total_amount = new_total
        contract.down_payment = new_down
        await db.flush()

        # 3) Sincronizar derivados
        await DealPriceService._sync_downstream(
            db,
            contract,
            new_total=new_total,
            user_id=user.id,
            had_installment_schedule=had_schedule,
        )

        await AuditService.log(
            db,
            user_id=user.id,
            action='deal.price_change',
            entity_name='workflow_instance',
            entity_id=workflow.id,
            old_values={
                'total_amount': str(old_total),
                'down_payment': str(old_down),
                'version': history_entry['version'] - 1,
            },
            new_values={
                'total_amount': str(new_total),
                'down_payment': str(new_down),
                'reason': reason,
                'user_id': str(user.id),
                'user_email': user.email,
                'role': DealPriceService._role_code(user, role_code),
                'changed_at': history_entry['changed_at'],
                'workflow_step': history_entry['workflow_step'],
                'workflow_instance_id': str(workflow.id),
                'contract_id': str(contract.id),
                'version': history_entry['version'],
                'lot_price': str(lot_price) if lot_price is not None else None,
                'significant_deviation_confirmed': confirm_significant_deviation,
            },
        )
        await db.refresh(contract, attribute_names=['payments'])
        return contract

    @staticmethod
    async def metadata_for_contract(
        db: AsyncSession,
        contract: Contract,
        *,
        user: User,
        role_code: str | None,
    ) -> dict[str, Any]:
        workflow = None
        if contract.workflow_instance_id:
            workflow = await db.get(WorkflowInstance, contract.workflow_instance_id)
        lot = await db.get(Lot, contract.lot_id) if contract.lot_id else None
        lot_price = DealPriceService._quantize(Decimal(str(lot.price))) if lot else None
        deal_price = DealPriceService.get_deal_price(workflow)
        if deal_price is None:
            deal_price = DealPriceService._quantize(Decimal(str(contract.total_amount)))
        can_change = await DealPriceService.can_change_price(
            db, contract, user=user, role_code=role_code
        )
        return {
            'can_change_price': can_change,
            'has_administrative_price_change': DealPriceService.has_administrative_price_change(
                workflow
            ),
            'price_version': DealPriceService.get_price_version(workflow),
            'price_change_history': DealPriceService.get_price_history(workflow),
            'lot_price': lot_price,
            'deal_price': deal_price,
            'price_locked_after_payment': DealPriceService.has_first_confirmed_payment(contract)
            or await DealPriceService.has_issued_receipt(db, contract),
        }
