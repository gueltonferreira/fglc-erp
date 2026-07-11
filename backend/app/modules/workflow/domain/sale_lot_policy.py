from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Lot, Reservation
from app.models.workflow import WorkflowInstance
from app.modules.workflow.definitions.sale_lot_states import SALE_LOT_TERMINAL_STATES
from app.modules.workflow.domain.exceptions import WorkflowConflictError, WorkflowRuleViolationError


class SaleLotPolicy:
    """Regras únicas de alocação de lotes — partilhadas por workflow, reservas e guards."""

    @staticmethod
    async def lot_ids_in_active_workflows(
        db: AsyncSession, *, exclude_instance_id: UUID | None = None
    ) -> set[UUID]:
        query = select(WorkflowInstance.lot_id).where(
            WorkflowInstance.lot_id.isnot(None),
            WorkflowInstance.deleted_at.is_(None),
            WorkflowInstance.current_state.notin_(SALE_LOT_TERMINAL_STATES),
        )
        if exclude_instance_id is not None:
            query = query.where(WorkflowInstance.id != exclude_instance_id)
        result = await db.execute(query)
        return {lot_id for lot_id in result.scalars().all() if lot_id is not None}

    @staticmethod
    async def assert_linkable(
        db: AsyncSession,
        lot: Lot,
        *,
        instance_id: UUID | None = None,
        current_lot_id: UUID | None = None,
    ) -> None:
        if lot.deleted_at is not None:
            raise WorkflowRuleViolationError('Lote não encontrado')
        if current_lot_id == lot.id:
            return
        if lot.status != 'available':
            raise WorkflowRuleViolationError(
                f'O lote não está disponível para associação (estado: {lot.status})'
            )
        blocked = await SaleLotPolicy.lot_ids_in_active_workflows(
            db, exclude_instance_id=instance_id
        )
        if lot.id in blocked:
            raise WorkflowConflictError(
                'O lote já está associado a outro fluxo de venda activo'
            )

    @staticmethod
    async def assert_reservable(
        db: AsyncSession,
        lot: Lot,
        *,
        exclude_reservation_id: UUID | None = None,
    ) -> None:
        if lot.deleted_at is not None:
            raise WorkflowRuleViolationError('Lote não encontrado')
        if lot.status not in ('available', 'reserved'):
            raise WorkflowRuleViolationError(
                f'O lote não está disponível para reserva (estado: {lot.status})'
            )
        query = select(Reservation).where(
            Reservation.lot_id == lot.id,
            Reservation.status == 'active',
            Reservation.deleted_at.is_(None),
        )
        if exclude_reservation_id:
            query = query.where(Reservation.id != exclude_reservation_id)
        existing = (await db.execute(query)).scalar_one_or_none()
        if existing:
            raise WorkflowRuleViolationError('Já existe uma reserva activa para este lote')

    @staticmethod
    def assert_workflow_managed_contract(contract, *, action: str) -> None:
        if contract.workflow_instance_id:
            raise WorkflowRuleViolationError(
                f'{action} deve ser efectuada no fluxo do negócio associado'
            )
