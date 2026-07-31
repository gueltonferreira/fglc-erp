"""Workflow integration — settlement obligations on lot sale."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Lot
from app.models.workflow import WorkflowInstance
from app.modules.settlements.services.settlement_service import SettlementService
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError
from app.modules.workflow.domain.value_objects import TransitionPayload


def _transition_marks_lot_sold(payload: TransitionPayload, *, from_state: str) -> bool:
    if payload.to_state == SaleLotState.PAID_OFF:
        return True
    if payload.to_state == SaleLotState.CONTRACT_SIGNED and from_state == SaleLotState.PAID_OFF:
        return True
    return payload.to_state in {
        SaleLotState.LOT_DELIVERED,
        SaleLotState.DOCUMENTATION,
        SaleLotState.COMPLETED,
    }


class SaleLotSettlementSyncEffect:
    """Create traceable settlement obligation when a lot becomes sold."""

    async def after_transition(
        self,
        db: AsyncSession,
        instance: WorkflowInstance,
        payload: TransitionPayload,
        *,
        from_state: str,
    ) -> None:
        if not _transition_marks_lot_sold(payload, from_state=from_state):
            return
        if not instance.lot_id:
            return

        lot = await db.get(Lot, instance.lot_id)
        if not lot or lot.deleted_at is not None:
            raise WorkflowRuleViolationError(
                'Não foi possível criar a liquidação — lote não encontrado.'
            )
        if lot.status != 'sold':
            await db.refresh(lot)
        if lot.status != 'sold':
            raise WorkflowRuleViolationError(
                'Não foi possível criar a liquidação — o lote ainda não está vendido.'
            )

        await SettlementService.ensure_settlement_for_sold_lot(
            db,
            lot_id=lot.id,
            user_id=instance.owner_id,
        )


class SaleLotSettlementClosureGuard:
    """Block administrative closure while settlement balance remains outstanding."""

    async def before_transition(
        self,
        db: AsyncSession,
        instance: WorkflowInstance,
        payload: TransitionPayload,
    ) -> None:
        if payload.to_state != SaleLotState.COMPLETED:
            return
        blocker = await SettlementService.get_closure_blocker_for_workflow(db, instance.id)
        if blocker:
            raise WorkflowRuleViolationError(blocker)
