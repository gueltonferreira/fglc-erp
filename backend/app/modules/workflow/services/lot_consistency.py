"""Lot ↔ workflow status consistency — repair and guards.

Root cause of production desync: reservation cancel (and similar paths) could set
``lots.status='available'`` while a non-terminal ``workflow_instances`` row still
held the lot. Employees then saw free lots that refused reservation (409).
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Lot
from app.models.workflow import WorkflowInstance
from app.modules.workflow.definitions.sale_lot_states import (
    SALE_LOT_TERMINAL_STATES,
    SaleLotState,
)

_STATE_TO_LOT_STATUS: dict[str, str] = {
    SaleLotState.RESERVATION: 'reserved',
    SaleLotState.ENTRADA_RECEBIDA: 'in_payment',
    SaleLotState.CONTRACT_SIGNED: 'in_payment',
    SaleLotState.PAYMENT_PLAN: 'in_payment',
    SaleLotState.IN_PAYMENT: 'in_payment',
    SaleLotState.PAID_OFF: 'sold',
    SaleLotState.LOT_DELIVERED: 'sold',
    SaleLotState.DOCUMENTATION: 'sold',
    SaleLotState.COMPLETED: 'sold',
}


class LotConsistencyService:
    @staticmethod
    def lot_status_for_workflow_state(state: str) -> str | None:
        return _STATE_TO_LOT_STATUS.get(state)

    @staticmethod
    async def active_workflows_for_lot(
        db: AsyncSession, lot_id: UUID
    ) -> list[WorkflowInstance]:
        result = await db.execute(
            select(WorkflowInstance)
            .where(
                WorkflowInstance.lot_id == lot_id,
                WorkflowInstance.deleted_at.is_(None),
                WorkflowInstance.current_state.notin_(SALE_LOT_TERMINAL_STATES),
            )
            .order_by(WorkflowInstance.updated_at.desc(), WorkflowInstance.created_at.desc())
        )
        return list(result.scalars().all())

    @staticmethod
    async def repair(db: AsyncSession) -> dict[str, int]:
        """Reconcile lot.status with open sale workflows. Cancels duplicate orphans.

        Returns counts: ``lots_synced``, ``workflows_cancelled``, ``still_inconsistent``.
        """
        open_wfs = (
            await db.execute(
                select(WorkflowInstance).where(
                    WorkflowInstance.lot_id.isnot(None),
                    WorkflowInstance.deleted_at.is_(None),
                    WorkflowInstance.current_state.notin_(SALE_LOT_TERMINAL_STATES),
                )
            )
        ).scalars().all()

        by_lot: dict[UUID, list[WorkflowInstance]] = {}
        for wf in open_wfs:
            assert wf.lot_id is not None
            by_lot.setdefault(wf.lot_id, []).append(wf)

        lots_synced = 0
        workflows_cancelled = 0
        now = datetime.now(UTC)

        for lot_id, wfs in by_lot.items():
            wfs_sorted = sorted(
                wfs,
                key=lambda w: (w.updated_at or w.created_at or now),
                reverse=True,
            )
            keeper = wfs_sorted[0]
            for orphan in wfs_sorted[1:]:
                orphan.current_state = SaleLotState.CANCELLED
                orphan.cancelled_at = now
                orphan.cancelled_reason = (
                    'Cancelamento automático: fluxo duplicado no mesmo lote '
                    '(consistência lote/workflow)'
                )
                workflows_cancelled += 1

            lot = await db.get(Lot, lot_id)
            if not lot or lot.deleted_at is not None:
                continue
            expected = LotConsistencyService.lot_status_for_workflow_state(keeper.current_state)
            if expected and lot.status != expected:
                lot.status = expected
                lots_synced += 1
            elif expected is None and keeper.current_state in {
                SaleLotState.LEAD,
                SaleLotState.VISIT_SCHEDULED,
                SaleLotState.VISIT_COMPLETED,
                SaleLotState.QUALIFIED,
            }:
                # Pre-reservation commercial states must not lock lot as reserved,
                # but lot must remain available and free of reservation status.
                if lot.status not in ('available',):
                    # Only reclaim if somehow reserved without reservation state
                    pass

        await db.flush()

        # Detect residual: available + open reservation+ workflow
        residual = (
            await db.execute(
                select(WorkflowInstance.id)
                .join(Lot, Lot.id == WorkflowInstance.lot_id)
                .where(
                    Lot.deleted_at.is_(None),
                    Lot.status == 'available',
                    WorkflowInstance.deleted_at.is_(None),
                    WorkflowInstance.current_state.notin_(SALE_LOT_TERMINAL_STATES),
                    WorkflowInstance.current_state.in_(tuple(_STATE_TO_LOT_STATUS.keys())),
                )
            )
        ).scalars().all()

        return {
            'lots_synced': lots_synced,
            'workflows_cancelled': workflows_cancelled,
            'still_inconsistent': len(residual),
        }
