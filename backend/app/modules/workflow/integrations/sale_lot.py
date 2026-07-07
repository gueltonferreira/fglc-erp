from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.crm import Lead
from app.models.real_estate import Lot
from app.models.workflow import WorkflowInstance
from app.modules.crm.constants import LeadStatus
from app.modules.workflow.definitions.sale_lot_states import SaleLotState, SALE_LOT_TERMINAL_STATES
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError
from app.modules.workflow.domain.value_objects import TransitionPayload
from app.modules.sales.services.contract_service import ContractService
from app.modules.sales.services.finance_helper import SaleFinanceHelper


class SaleLotCancelGuard:
    async def before_transition(
        self,
        db: AsyncSession,
        instance: WorkflowInstance,
        payload: TransitionPayload,
    ) -> None:
        if payload.to_state != SaleLotState.CANCELLED:
            return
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
        if lot.status not in ('available', 'reserved'):
            raise WorkflowRuleViolationError(
                f'O lote não está disponível para reserva (estado: {lot.status})'
            )
        if lot.status == 'reserved':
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
                    'O lote já está reservado noutro fluxo activo'
                )


class SaleLotContractGuard:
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
            raise WorkflowRuleViolationError(
                'É necessário criar o contrato antes de avançar para Entrada Recebida'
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
        elif payload.to_state == SaleLotState.IN_PAYMENT:
            await ContractService.activate_contract(db, contract)
        elif payload.to_state == SaleLotState.PAID_OFF:
            await ContractService.mark_paid_off(db, contract)
        elif payload.to_state == SaleLotState.CANCELLED:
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
        elif payload.to_state in {
            SaleLotState.ENTRADA_RECEBIDA,
            SaleLotState.CONTRACT_SIGNED,
            SaleLotState.IN_PAYMENT,
        }:
            lot.status = 'in_payment'
        elif payload.to_state == SaleLotState.PAID_OFF:
            lot.status = 'sold'
        elif payload.to_state == SaleLotState.CANCELLED:
            if from_state in {
                SaleLotState.RESERVATION,
                SaleLotState.ENTRADA_RECEBIDA,
                SaleLotState.CONTRACT_SIGNED,
                SaleLotState.IN_PAYMENT,
            }:
                lot.status = 'available'
        await db.flush()


WORKFLOW_TO_LEAD_STATUS: dict[str, str] = {
    SaleLotState.LEAD: LeadStatus.NEW,
    SaleLotState.QUALIFIED: LeadStatus.CONTACTED,
    SaleLotState.VISIT_SCHEDULED: LeadStatus.VISIT_SCHEDULED,
    SaleLotState.RESERVATION: LeadStatus.RESERVATION,
    SaleLotState.ENTRADA_RECEBIDA: LeadStatus.NEGOTIATION,
    SaleLotState.CONTRACT_SIGNED: LeadStatus.NEGOTIATION,
    SaleLotState.IN_PAYMENT: LeadStatus.NEGOTIATION,
    SaleLotState.PAID_OFF: LeadStatus.NEGOTIATION,
    SaleLotState.LOT_DELIVERED: LeadStatus.NEGOTIATION,
    SaleLotState.DUAT_ISSUED: LeadStatus.NEGOTIATION,
    SaleLotState.COMPLETED: LeadStatus.CONVERTED,
    SaleLotState.CANCELLED: LeadStatus.LOST,
}

LEAD_STATUS_TO_WORKFLOW: dict[str, str] = {
    LeadStatus.NEW: SaleLotState.LEAD,
    LeadStatus.CONTACTED: SaleLotState.QUALIFIED,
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
