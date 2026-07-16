from uuid import UUID

from sqlalchemy import String, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.lot_format import apply_lot_dimension_defaults
from app.models.real_estate import Development, Lot
from app.schemas.lot import LotCreate, LotUpdate
from app.services.development_service import DevelopmentService


class LotService:
    @staticmethod
    def _active(query):
        return query.where(Lot.deleted_at.is_(None))

    @staticmethod
    async def list(
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 50,
        search: str | None = None,
        development_id: UUID | None = None,
        status: str | None = None,
    ):
        query = (
            select(Lot)
            .options(selectinload(Lot.development))
            .order_by(Lot.lot_number)
        )
        query = LotService._active(query)
        if development_id:
            query = query.where(Lot.development_id == development_id)
        if status:
            query = query.where(Lot.status == status)
            if status == 'available':
                from app.modules.workflow.definitions.sale_lot_states import SaleLotState
                from app.modules.workflow.domain.sale_lot_policy import SaleLotPolicy
                from app.models.workflow import WorkflowInstance

                # Defense-in-depth: never offer lots locked by open post-qualification workflows.
                blocked = await SaleLotPolicy.lot_ids_in_active_workflows(db)
                locking_states = (
                    SaleLotState.RESERVATION,
                    SaleLotState.ENTRADA_RECEBIDA,
                    SaleLotState.CONTRACT_SIGNED,
                    SaleLotState.PAYMENT_PLAN,
                    SaleLotState.IN_PAYMENT,
                    SaleLotState.PAID_OFF,
                    SaleLotState.LOT_DELIVERED,
                    SaleLotState.DOCUMENTATION,
                )
                locking = (
                    await db.execute(
                        select(WorkflowInstance.lot_id).where(
                            WorkflowInstance.lot_id.isnot(None),
                            WorkflowInstance.deleted_at.is_(None),
                            WorkflowInstance.current_state.in_(locking_states),
                        )
                    )
                ).scalars().all()
                blocked |= {lid for lid in locking if lid is not None}
                if blocked:
                    query = query.where(Lot.id.notin_(blocked))
        if search:
            term = f'%{search.strip()}%'
            query = query.join(Development, Lot.development_id == Development.id)
            query = query.where(
                Lot.lot_number.ilike(term)
                | Lot.block.ilike(term)
                | Lot.registry_number.ilike(term)
                | Development.name.ilike(term)
                | Development.code.ilike(term)
                | Lot.lot_type.ilike(term)
                | cast(Lot.area, String).ilike(term)
                | cast(Lot.width, String).ilike(term)
                | cast(Lot.length, String).ilike(term)
                | cast(Lot.price, String).ilike(term)
            )
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar_one()
        result = await db.execute(query.offset(skip).limit(limit))
        return result.scalars().all(), total

    @staticmethod
    async def get_by_id(db: AsyncSession, lot_id: UUID) -> Lot | None:
        query = LotService._active(
            select(Lot)
            .options(selectinload(Lot.development))
            .where(Lot.id == lot_id)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def create(db: AsyncSession, data: LotCreate) -> Lot:
        development = await DevelopmentService.get_by_id(db, data.development_id)
        if not development:
            raise ValueError('Development not found')
        payload = apply_lot_dimension_defaults(data.model_dump())
        payload['status'] = 'available'
        lot = Lot(**payload)
        db.add(lot)
        await db.flush()
        await db.refresh(lot, attribute_names=['development'])
        return lot

    @staticmethod
    async def update(db: AsyncSession, lot: Lot, data: LotUpdate) -> Lot:
        updates = apply_lot_dimension_defaults(data.model_dump(exclude_unset=True))
        if 'status' in updates and updates['status'] != lot.status:
            if lot.status in ('reserved', 'in_payment', 'sold'):
                raise ValueError(
                    'O estado do lote só pode ser alterado pelo fluxo de venda'
                )
        for field, value in updates.items():
            setattr(lot, field, value)
        await db.flush()
        await db.refresh(lot, attribute_names=['development'])
        return lot

    @staticmethod
    async def soft_delete(db: AsyncSession, lot: Lot) -> None:
        if lot.status != 'available':
            raise ValueError(
                'Não é possível eliminar lote reservado, em pagamento ou vendido'
            )
        lot.soft_delete()
        await db.flush()

    @staticmethod
    async def count_by_status(db: AsyncSession, status: str) -> int:
        query = select(func.count()).select_from(Lot).where(
            Lot.status == status,
            Lot.deleted_at.is_(None),
        )
        return (await db.execute(query)).scalar_one()
