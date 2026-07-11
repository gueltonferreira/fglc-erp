from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Lot
from app.modules.workflow.domain.exceptions import WorkflowNotFoundError


class LotAllocationService:
    """Bloqueio pessimista de lotes — evita dupla reserva/venda em concorrência."""

    @staticmethod
    async def lock_lot(db: AsyncSession, lot_id: UUID) -> Lot:
        lot = (
            await db.execute(
                select(Lot)
                .where(Lot.id == lot_id, Lot.deleted_at.is_(None))
                .with_for_update()
            )
        ).scalar_one_or_none()
        if not lot:
            raise WorkflowNotFoundError('Lote não encontrado')
        return lot
