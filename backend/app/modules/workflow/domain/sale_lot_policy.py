from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Lot
from app.models.workflow import WorkflowInstance
from app.modules.workflow.definitions.sale_lot_states import SALE_LOT_TERMINAL_STATES
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError
from app.platform.invariants.compat import run_or_workflow
from app.platform.invariants.context import InvariantContext
from app.platform.invariants.engine import InvariantEngine
from app.platform.invariants.operations import InvariantOperation


class SaleLotPolicy:
    """Regras únicas de alocação de lotes — delega ao Business Invariants layer."""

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
        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.LOT_LINK_SALE,
                InvariantContext(
                    lot_id=lot.id,
                    exclude_workflow_id=instance_id,
                    extras={'current_lot_id': current_lot_id} if current_lot_id else {},
                ),
            )
        )

    @staticmethod
    async def assert_reservable(
        db: AsyncSession,
        lot: Lot,
        *,
        exclude_reservation_id: UUID | None = None,
    ) -> None:
        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.LOT_RESERVE,
                InvariantContext(
                    lot_id=lot.id,
                    exclude_reservation_id=exclude_reservation_id,
                ),
            )
        )

    @staticmethod
    def assert_workflow_managed_contract(contract, *, action: str) -> None:
        if contract.workflow_instance_id:
            raise WorkflowRuleViolationError(
                f'{action} deve ser efectuada no fluxo do negócio associado'
            )
