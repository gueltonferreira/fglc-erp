from uuid import UUID

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.crm import Lead
from app.models.real_estate import Lot
from app.models.workflow import WorkflowInstance
from app.modules.crm.constants import LeadStatus
from app.modules.workflow.definitions.sale_lot_states import SaleLotState, SALE_LOT_TERMINAL_STATES
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError
from app.modules.workflow.domain.value_objects import TransitionPayload
from app.modules.workflow.domain.sale_lot_paths import (
    is_full_cash_path,
    resolve_payment_path,
)
from app.modules.finance.services.calculator import FinanceCalculator
from app.modules.finance.services.receivable_service import ReceivableService
from app.modules.sales.services.contract_service import ContractService
from app.modules.sales.services.finance_helper import SaleFinanceHelper

logger = logging.getLogger(__name__)


class SaleLotCancelGuard:
    _NON_CANCELLABLE_FROM: frozenset[str] = frozenset({
        SaleLotState.PAID_OFF,
        SaleLotState.LOT_DELIVERED,
        SaleLotState.DOCUMENTATION,
        SaleLotState.COMPLETED,
    })

    async def before_transition(
        self,
        db: AsyncSession,
        instance: WorkflowInstance,
        payload: TransitionPayload,
    ) -> None:
        if payload.to_state != SaleLotState.CANCELLED:
            return
        if from_state := instance.current_state:
            if from_state in self._NON_CANCELLABLE_FROM:
                raise WorkflowRuleViolationError(
                    'Não é possível cancelar após quitação ou entrega do lote'
                )
        contract = await SaleFinanceHelper.get_contract_by_workflow(db, instance.id)
        if contract and SaleFinanceHelper.is_fully_paid(contract):
            raise WorkflowRuleViolationError(
                'Não é possível cancelar após quitação integral do contrato'
            )
        if not (payload.observations and payload.observations.strip()):
            raise WorkflowRuleViolationError(
                'Observações obrigatórias para cancelar o processo'
            )


class SaleLotRequireLotGuard:
    async def before_transition(
        self,
        db: AsyncSession,
        instance: WorkflowInstance,
        payload: TransitionPayload,
    ) -> None:
        if payload.to_state != SaleLotState.RESERVATION:
            return
        if not instance.lot_id:
            logger.error(
                "Reservation transition blocked: workflow_instance.lot_id is NULL",
                extra={
                    "workflow_id": str(instance.id),
                    "workflow_instance_id": str(instance.id),
                    "workflow_instance_current_state": str(instance.current_state),
                    "workflow_instance_lot_id": None,
                    "workflow_instance_client_id": str(instance.client_id)
                    if instance.client_id
                    else None,
                    "workflow_instance_contract_id": str(instance.contract_id)
                    if instance.contract_id
                    else None,
                    "to_state": str(payload.to_state),
                },
            )
            raise WorkflowRuleViolationError(
                'É necessário associar um lote antes de avançar para Reserva'
            )


class SaleLotClientGuard:
    async def before_transition(
        self,
        db: AsyncSession,
        instance: WorkflowInstance,
        payload: TransitionPayload,
    ) -> None:
        if payload.to_state not in {
            SaleLotState.RESERVATION,
            SaleLotState.ENTRADA_RECEBIDA,
            SaleLotState.CONTRACT_SIGNED,
            SaleLotState.PAYMENT_PLAN,
        }:
            return
        if instance.client_id:
            return
        lead = await db.get(Lead, instance.lead_id)
        if not lead:
            raise WorkflowRuleViolationError('Lead associado não encontrado')
        if not lead.client_id:
            from app.modules.crm.services.lead_service import LeadService

            await LeadService.convert_to_client(db, lead)
            instance.client_id = lead.client_id
        else:
            instance.client_id = lead.client_id


class SaleLotLotAvailabilityGuard:
    async def before_transition(
        self,
        db: AsyncSession,
        instance: WorkflowInstance,
        payload: TransitionPayload,
    ) -> None:
        if payload.to_state != SaleLotState.RESERVATION or not instance.lot_id:
            return
        lot = await db.get(Lot, instance.lot_id)
        if not lot or lot.deleted_at is not None:
            raise WorkflowRuleViolationError('Lote não encontrado')
        if lot.status != 'available':
            raise WorkflowRuleViolationError(
                f'O lote não está disponível para reserva (estado: {lot.status})'
            )
        other = await db.execute(
            select(WorkflowInstance).where(
                WorkflowInstance.lot_id == lot.id,
                WorkflowInstance.id != instance.id,
                WorkflowInstance.deleted_at.is_(None),
                WorkflowInstance.current_state.notin_(SALE_LOT_TERMINAL_STATES),
            )
        )
        if other.scalar_one_or_none():
            raise WorkflowRuleViolationError(
                'O lote já está associado a outro fluxo de venda activo'
            )


class SaleLotContractGuard:
    async def before_transition(
        self,
        db: AsyncSession,
        instance: WorkflowInstance,
        payload: TransitionPayload,
    ) -> None:
        if payload.to_state not in {
            SaleLotState.ENTRADA_RECEBIDA,
            SaleLotState.CONTRACT_SIGNED,
            SaleLotState.PAYMENT_PLAN,
        }:
            return
        contract = await SaleFinanceHelper.get_contract_by_workflow(db, instance.id)
        if not contract:
            raise WorkflowRuleViolationError(
                'É necessário criar o contrato antes de avançar'
            )


class SaleLotDownPaymentGuard:
    async def before_transition(
        self,
        db: AsyncSession,
        instance: WorkflowInstance,
        payload: TransitionPayload,
    ) -> None:
        if payload.to_state != SaleLotState.ENTRADA_RECEBIDA:
            return
        contract = await SaleFinanceHelper.get_contract_by_workflow(db, instance.id)
        if not contract:
            return
        if contract.sale_modality == 'cash':
            if not SaleFinanceHelper.is_fully_paid(contract):
                raise WorkflowRuleViolationError(
                    'Registe o pagamento integral antes de avançar para Entrada Recebida'
                )
            return
        if not SaleFinanceHelper.is_down_payment_paid(contract):
            raise WorkflowRuleViolationError(
                'Registe o pagamento da entrada antes de avançar para Entrada Recebida'
            )


class SaleLotContractSignedGuard:
    async def before_transition(
        self,
        db: AsyncSession,
        instance: WorkflowInstance,
        payload: TransitionPayload,
    ) -> None:
        if payload.to_state != SaleLotState.CONTRACT_SIGNED:
            return
        contract = await SaleFinanceHelper.get_contract_by_workflow(db, instance.id)
        if not contract:
            raise WorkflowRuleViolationError(
                'É necessário criar o contrato antes de avançar para Contrato Assinado'
            )


class SaleLotPaidOffGuard:
    async def before_transition(
        self,
        db: AsyncSession,
        instance: WorkflowInstance,
        payload: TransitionPayload,
    ) -> None:
        if payload.to_state != SaleLotState.PAID_OFF:
            return
        contract = await SaleFinanceHelper.get_contract_by_workflow(db, instance.id)
        if not contract:
            raise WorkflowRuleViolationError(
                'É necessário criar o contrato antes de avançar para Quitado'
            )
        if not SaleFinanceHelper.is_fully_paid(contract):
            raise WorkflowRuleViolationError(
                'O contrato não está integralmente quitado'
            )
        if await ReceivableService.has_open_obligations(db, contract.id):
            raise WorkflowRuleViolationError(
                'Existem cobranças em aberto — liquide todas as obrigações antes da quitação'
            )


class SaleLotTerminalTimestampsEffect:
    async def after_transition(
        self,
        db: AsyncSession,
        instance: WorkflowInstance,
        payload: TransitionPayload,
        *,
        from_state: str,
    ) -> None:
        from datetime import UTC, datetime

        now = datetime.now(UTC)
        if payload.to_state == SaleLotState.COMPLETED:
            instance.completed_at = now
        if payload.to_state == SaleLotState.CANCELLED:
            instance.cancelled_at = now
            instance.cancelled_reason = payload.observations
        await db.flush()


class SaleLotContractLifecycleEffect:
    async def after_transition(
        self,
        db: AsyncSession,
        instance: WorkflowInstance,
        payload: TransitionPayload,
        *,
        from_state: str,
    ) -> None:
        contract = await SaleFinanceHelper.get_contract_by_workflow(db, instance.id)
        if not contract:
            return
        if payload.to_state == SaleLotState.CONTRACT_SIGNED:
            await ContractService.sign_contract(db, contract)
        elif payload.to_state == SaleLotState.PAYMENT_PLAN:
            payment_path = resolve_payment_path(instance, contract)
            if not is_full_cash_path(payment_path):
                await ContractService.ensure_payment_plan(db, contract)
        elif payload.to_state == SaleLotState.DOCUMENTATION:
            pass
        elif payload.to_state == SaleLotState.IN_PAYMENT:
            await ContractService.activate_contract(db, contract)
        elif payload.to_state == SaleLotState.PAID_OFF:
            await ContractService.mark_paid_off(db, contract)
        elif payload.to_state == SaleLotState.CANCELLED:
            from uuid import UUID

            from app.modules.finance_tasks.services import FinanceTaskService

            reason = (payload.observations or 'Cancelamento de venda').strip()
            actor_id = None
            if payload.metadata and payload.metadata.get('actor_id'):
                try:
                    actor_id = UUID(str(payload.metadata['actor_id']))
                except (TypeError, ValueError):
                    actor_id = None
            if actor_id is None:
                actor_id = instance.owner_id
            await FinanceTaskService.cancel_pending_for_workflow(
                db, instance.id, user_id=actor_id, reason=reason
            )
            await ContractService.rollback_payments_for_cancel(
                db, contract, user_id=actor_id, reason=reason
            )
            await ContractService.cancel_contract(db, contract)


class SaleLotLotSyncEffect:
    async def after_transition(
        self,
        db: AsyncSession,
        instance: WorkflowInstance,
        payload: TransitionPayload,
        *,
        from_state: str,
    ) -> None:
        if not instance.lot_id:
            return
        lot = await db.get(Lot, instance.lot_id)
        if not lot or lot.deleted_at is not None:
            return

        if payload.to_state == SaleLotState.RESERVATION:
            lot.status = 'reserved'
        elif payload.to_state == SaleLotState.CONTRACT_SIGNED and from_state == SaleLotState.PAID_OFF:
            # Caminho quitação total: contrato após quitado mantém lote vendido no mapa
            from app.platform.invariants.compat import run_or_workflow
            from app.platform.invariants.context import InvariantContext
            from app.platform.invariants.engine import InvariantEngine
            from app.platform.invariants.operations import InvariantOperation

            await run_or_workflow(
                InvariantEngine.assert_operation(
                    db,
                    InvariantOperation.LOT_MARK_SOLD,
                    InvariantContext(
                        lot_id=lot.id,
                        contract_id=instance.contract_id,
                    ),
                )
            )
            lot.status = 'sold'
        elif payload.to_state in {
            SaleLotState.ENTRADA_RECEBIDA,
            SaleLotState.CONTRACT_SIGNED,
            SaleLotState.PAYMENT_PLAN,
            SaleLotState.IN_PAYMENT,
        }:
            lot.status = 'in_payment'
        elif payload.to_state == SaleLotState.PAID_OFF:
            from app.platform.invariants.compat import run_or_workflow
            from app.platform.invariants.context import InvariantContext
            from app.platform.invariants.engine import InvariantEngine
            from app.platform.invariants.operations import InvariantOperation

            await run_or_workflow(
                InvariantEngine.assert_operation(
                    db,
                    InvariantOperation.LOT_MARK_SOLD,
                    InvariantContext(
                        lot_id=lot.id,
                        contract_id=instance.contract_id,
                    ),
                )
            )
            lot.status = 'sold'
        elif payload.to_state in {
            SaleLotState.LOT_DELIVERED,
            SaleLotState.DOCUMENTATION,
            SaleLotState.COMPLETED,
        }:
            from app.platform.invariants.compat import run_or_workflow
            from app.platform.invariants.context import InvariantContext
            from app.platform.invariants.engine import InvariantEngine
            from app.platform.invariants.operations import InvariantOperation

            await run_or_workflow(
                InvariantEngine.assert_operation(
                    db,
                    InvariantOperation.LOT_MARK_SOLD,
                    InvariantContext(
                        lot_id=lot.id,
                        contract_id=instance.contract_id,
                    ),
                )
            )
            lot.status = 'sold'
        elif payload.to_state == SaleLotState.CANCELLED:
            if from_state in {
                SaleLotState.RESERVATION,
                SaleLotState.ENTRADA_RECEBIDA,
                SaleLotState.CONTRACT_SIGNED,
                SaleLotState.PAYMENT_PLAN,
                SaleLotState.IN_PAYMENT,
            }:
                lot.status = 'available'
            elif from_state in {
                SaleLotState.PAID_OFF,
                SaleLotState.LOT_DELIVERED,
                SaleLotState.DOCUMENTATION,
            }:
                lot.status = 'sold'
        await db.flush()


class SaleLotReservationSyncEffect:
    """Mantém a entidade Reservation sincronizada com transições do fluxo de venda."""

    _POST_RESERVATION_STATES = frozenset({
        SaleLotState.ENTRADA_RECEBIDA,
        SaleLotState.CONTRACT_SIGNED,
        SaleLotState.PAYMENT_PLAN,
        SaleLotState.IN_PAYMENT,
        SaleLotState.PAID_OFF,
        SaleLotState.LOT_DELIVERED,
        SaleLotState.DOCUMENTATION,
        SaleLotState.COMPLETED,
    })

    async def after_transition(
        self,
        db: AsyncSession,
        instance: WorkflowInstance,
        payload: TransitionPayload,
        *,
        from_state: str,
    ) -> None:
        from app.modules.reservations.services.reservation_service import ReservationService

        if payload.to_state == SaleLotState.RESERVATION:
            await ReservationService.ensure_for_workflow(
                db,
                instance,
                notes=payload.observations,
            )
        elif payload.to_state == SaleLotState.CANCELLED:
            await ReservationService.cancel_for_workflow(db, instance)
        elif (
            from_state == SaleLotState.RESERVATION
            and payload.to_state in self._POST_RESERVATION_STATES
        ):
            await ReservationService.mark_converted_for_workflow(db, instance)


WORKFLOW_TO_LEAD_STATUS: dict[str, str] = {
    SaleLotState.LEAD: LeadStatus.NEW,
    SaleLotState.VISIT_SCHEDULED: LeadStatus.VISIT_SCHEDULED,
    SaleLotState.VISIT_COMPLETED: LeadStatus.CONTACTED,
    SaleLotState.QUALIFIED: LeadStatus.CONTACTED,
    SaleLotState.RESERVATION: LeadStatus.RESERVATION,
    SaleLotState.ENTRADA_RECEBIDA: LeadStatus.NEGOTIATION,
    SaleLotState.CONTRACT_SIGNED: LeadStatus.NEGOTIATION,
    SaleLotState.PAYMENT_PLAN: LeadStatus.NEGOTIATION,
    SaleLotState.IN_PAYMENT: LeadStatus.NEGOTIATION,
    SaleLotState.PAID_OFF: LeadStatus.NEGOTIATION,
    SaleLotState.LOT_DELIVERED: LeadStatus.NEGOTIATION,
    SaleLotState.DOCUMENTATION: LeadStatus.NEGOTIATION,
    SaleLotState.COMPLETED: LeadStatus.CONVERTED,
    SaleLotState.CANCELLED: LeadStatus.LOST,
}

LEAD_STATUS_TO_WORKFLOW: dict[str, str] = {
    LeadStatus.NEW: SaleLotState.LEAD,
    LeadStatus.CONTACTED: SaleLotState.VISIT_COMPLETED,
    LeadStatus.VISIT_SCHEDULED: SaleLotState.VISIT_SCHEDULED,
    LeadStatus.RESERVATION: SaleLotState.RESERVATION,
    LeadStatus.LOST: SaleLotState.CANCELLED,
}


class SaleLotLeadSyncEffect:
    async def after_transition(
        self,
        db: AsyncSession,
        instance: WorkflowInstance,
        payload: TransitionPayload,
        *,
        from_state: str,
    ) -> None:
        from datetime import UTC, datetime

        lead_status = WORKFLOW_TO_LEAD_STATUS.get(payload.to_state)
        if not lead_status:
            return
        lead = await db.get(Lead, instance.lead_id)
        if not lead or lead.deleted_at is not None:
            return
        if lead.status == LeadStatus.CONVERTED and payload.to_state != SaleLotState.CANCELLED:
            return
        lead.status = lead_status
        if payload.to_state == SaleLotState.CANCELLED and payload.observations:
            lead.lost_reason = payload.observations
        if payload.to_state == SaleLotState.COMPLETED and not lead.converted_at:
            lead.converted_at = datetime.now(UTC)
        await db.flush()
