"""Workflow integration — sync obligations when lots are sold."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Lot
from app.models.workflow import WorkflowInstance
from app.modules.development_obligations.services.obligation_service import (
    DevelopmentObligationService,
)
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.domain.value_objects import TransitionPayload


class SaleLotObligationSyncEffect:
    """Recalculate development financial obligations when a lot becomes sold."""

    _SOLD_STATES = frozenset({
        SaleLotState.PAID_OFF,
        SaleLotState.CONTRACT_SIGNED,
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
        if not instance.lot_id:
            return
        lot = await db.get(Lot, instance.lot_id)
        if not lot or lot.deleted_at is not None:
            return
        if lot.status != 'sold':
            return
        await DevelopmentObligationService.sync_for_lot(db, lot.id)
