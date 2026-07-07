from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit_service import AuditService
from app.models.real_estate import Client, Development, Lot, Reservation
from app.models.workflow import WorkflowInstance
from app.modules.reservations.schemas.reservation import ReservationCreate, ReservationResponse
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.domain.exceptions import (
    InvalidTransitionError,
    WorkflowNotFoundError,
    WorkflowRuleViolationError,
)
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService


class ReservationService:
    ACTIVE_STATUS = 'active'

    @staticmethod
    def _active(query):
        return query.where(Reservation.deleted_at.is_(None))

    @staticmethod
    async def _next_number(db: AsyncSession) -> str:
        count = (await db.execute(select(func.count()).select_from(Reservation))).scalar_one()
        return f'RES-{count + 1:04d}'

    @staticmethod
    async def _to_response(db: AsyncSession, reservation: Reservation) -> ReservationResponse:
        client_name = None
        lot_number = None
        development_name = None
        seller_name = None
        client = await db.get(Client, reservation.client_id)
        if client:
            client_name = client.full_name
        lot = await db.get(Lot, reservation.lot_id)
        if lot:
            lot_number = lot.lot_number
            dev = await db.get(Development, lot.development_id)
            development_name = dev.name if dev else None
        if reservation.seller_id:
            from app.models.user import User

            seller = await db.get(User, reservation.seller_id)
            seller_name = seller.full_name if seller else None
        return ReservationResponse(
            id=reservation.id,
            reservation_number=reservation.reservation_number,
            client_id=reservation.client_id,
            lot_id=reservation.lot_id,
            lead_id=reservation.lead_id,
            workflow_instance_id=reservation.workflow_instance_id,
            seller_id=reservation.seller_id,
            valid_until=reservation.valid_until,
            status=reservation.status,
            notes=reservation.notes,
            cancelled_at=reservation.cancelled_at.isoformat() if reservation.cancelled_at else None,
            created_at=reservation.created_at.isoformat(),
            updated_at=reservation.updated_at.isoformat(),
            client_name=client_name,
            lot_number=lot_number,
            development_name=development_name,
            seller_name=seller_name,
        )

    @staticmethod
    async def _assert_lot_available(db: AsyncSession, lot: Lot, *, exclude_id: UUID | None = None) -> None:
        if lot.deleted_at is not None:
            raise WorkflowRuleViolationError('Lote não encontrado')
        if lot.status not in ('available', 'reserved'):
            raise WorkflowRuleViolationError(
                f'O lote não está disponível para reserva (estado: {lot.status})'
            )
        active_query = ReservationService._active(
            select(Reservation).where(
                Reservation.lot_id == lot.id,
                Reservation.status == ReservationService.ACTIVE_STATUS,
            )
        )
        if exclude_id:
            active_query = active_query.where(Reservation.id != exclude_id)
        existing = (await db.execute(active_query)).scalar_one_or_none()
        if existing and lot.status == 'available':
            raise WorkflowRuleViolationError('Já existe uma reserva activa para este lote')

    @staticmethod
    async def list(
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 50,
        status: str | None = None,
        client_id: UUID | None = None,
        lot_id: UUID | None = None,
    ) -> tuple[list[ReservationResponse], int]:
        query = select(Reservation).order_by(Reservation.created_at.desc())
        query = ReservationService._active(query)
        if status:
            query = query.where(Reservation.status == status)
        if client_id:
            query = query.where(Reservation.client_id == client_id)
        if lot_id:
            query = query.where(Reservation.lot_id == lot_id)
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar_one()
        result = await db.execute(query.offset(skip).limit(limit))
        items = [
            await ReservationService._to_response(db, row)
            for row in result.scalars().all()
        ]
        return items, total

    @staticmethod
    async def get_by_id(db: AsyncSession, reservation_id: UUID) -> Reservation | None:
        query = ReservationService._active(
            select(Reservation).where(Reservation.id == reservation_id)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def create(
        db: AsyncSession,
        data: ReservationCreate,
        *,
        seller_id: UUID | None,
    ) -> ReservationResponse:
        client = await db.get(Client, data.client_id)
        if not client or client.deleted_at is not None:
            raise WorkflowRuleViolationError('Cliente não encontrado')
        lot = await db.get(Lot, data.lot_id)
        if not lot:
            raise WorkflowRuleViolationError('Lote não encontrado')
        await ReservationService._assert_lot_available(db, lot)

        reservation = Reservation(
            reservation_number=await ReservationService._next_number(db),
            client_id=data.client_id,
            lot_id=data.lot_id,
            lead_id=data.lead_id,
            workflow_instance_id=data.workflow_instance_id,
            seller_id=seller_id,
            valid_until=data.valid_until,
            status=ReservationService.ACTIVE_STATUS,
            notes=data.notes,
        )
        db.add(reservation)
        lot.status = 'reserved'
        await db.flush()

        if data.workflow_instance_id:
            instance = await db.get(WorkflowInstance, data.workflow_instance_id)
            if not instance or instance.deleted_at is not None:
                raise WorkflowNotFoundError('Negócio não encontrado')
            instance.client_id = data.client_id
            instance.lot_id = data.lot_id
            if not instance.development_id:
                instance.development_id = lot.development_id
            await db.flush()
            if instance.current_state != SaleLotState.RESERVATION:
                try:
                    await SaleWorkflowService.transition(
                        db,
                        instance.id,
                        to_state=SaleLotState.RESERVATION,
                        user_id=seller_id,
                        observations='Reserva de lote registada',
                    )
                except (InvalidTransitionError, WorkflowRuleViolationError):
                    pass

        await AuditService.log(
            db,
            user_id=seller_id,
            action='reservation.create',
            entity_name='reservation',
            entity_id=reservation.id,
            new_values={
                'reservation_number': reservation.reservation_number,
                'client_id': str(data.client_id),
                'lot_id': str(data.lot_id),
                'workflow_instance_id': str(data.workflow_instance_id) if data.workflow_instance_id else None,
            },
        )
        await db.refresh(reservation)
        return await ReservationService._to_response(db, reservation)

    @staticmethod
    async def cancel(
        db: AsyncSession,
        reservation: Reservation,
        *,
        user_id: UUID | None,
    ) -> ReservationResponse:
        if reservation.status != ReservationService.ACTIVE_STATUS:
            raise WorkflowRuleViolationError('Reserva não está activa')
        old_status = reservation.status
        reservation.status = 'cancelled'
        reservation.cancelled_at = datetime.now(UTC)

        lot = await db.get(Lot, reservation.lot_id)
        if lot and lot.status == 'reserved':
            other_active = (
                await db.execute(
                    ReservationService._active(
                        select(Reservation).where(
                            Reservation.lot_id == lot.id,
                            Reservation.status == ReservationService.ACTIVE_STATUS,
                            Reservation.id != reservation.id,
                        )
                    )
                )
            ).scalar_one_or_none()
            if not other_active:
                lot.status = 'available'

        await AuditService.log(
            db,
            user_id=user_id,
            action='reservation.cancel',
            entity_name='reservation',
            entity_id=reservation.id,
            old_values={'status': old_status},
            new_values={'status': 'cancelled'},
        )
        await db.flush()
        return await ReservationService._to_response(db, reservation)
