from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, or_, select, text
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
from app.modules.workflow.domain.sale_lot_policy import SaleLotPolicy
from app.services.lot_allocation_service import LotAllocationService


class ReservationService:
    ACTIVE_STATUS = 'active'
    CONVERTED_STATUS = 'converted'

    @staticmethod
    def _active(query):
        return query.where(Reservation.deleted_at.is_(None))

    @staticmethod
    async def _next_number(db: AsyncSession) -> str:
        year = datetime.now(UTC).year
        await db.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': int(f'4{year}')})
        regex = r'^RES-([0-9]+)$'
        max_seq = (
            await db.execute(
                text(
                    """
                    SELECT COALESCE(
                        MAX(CAST(regexp_replace(reservation_number, :regex, '\\1') AS INTEGER)),
                        0
                    )
                    FROM reservations
                    WHERE reservation_number ~ :regex
                    """
                ),
                {'regex': regex},
            )
        ).scalar_one()
        return f'RES-{(max_seq + 1):04d}'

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
        await SaleLotPolicy.assert_reservable(db, lot, exclude_reservation_id=exclude_id)

    @staticmethod
    async def _get_active_for_workflow(
        db: AsyncSession, instance: WorkflowInstance
    ) -> Reservation | None:
        query = ReservationService._active(
            select(Reservation).where(
                Reservation.status == ReservationService.ACTIVE_STATUS,
                or_(
                    Reservation.workflow_instance_id == instance.id,
                    Reservation.lot_id == instance.lot_id,
                )
                if instance.lot_id
                else Reservation.workflow_instance_id == instance.id,
            )
        )
        return (await db.execute(query)).scalar_one_or_none()

    @staticmethod
    async def ensure_for_workflow(
        db: AsyncSession,
        instance: WorkflowInstance,
        *,
        seller_id: UUID | None = None,
        notes: str | None = None,
    ) -> Reservation | None:
        """Garante registo de reserva quando o negócio avança para Reserva."""
        if not instance.lot_id or not instance.client_id:
            return None

        existing = await ReservationService._get_active_for_workflow(db, instance)
        if existing:
            if not existing.workflow_instance_id:
                existing.workflow_instance_id = instance.id
            if not existing.lead_id and instance.lead_id:
                existing.lead_id = instance.lead_id
            await db.flush()
            return existing

        lot = await LotAllocationService.lock_lot(db, instance.lot_id)
        if not lot or lot.deleted_at is not None:
            return None

        reservation = Reservation(
            reservation_number=await ReservationService._next_number(db),
            client_id=instance.client_id,
            lot_id=instance.lot_id,
            lead_id=instance.lead_id,
            workflow_instance_id=instance.id,
            seller_id=seller_id or instance.owner_id or instance.started_by_id,
            status=ReservationService.ACTIVE_STATUS,
            notes=notes,
        )
        db.add(reservation)
        lot.status = 'reserved'
        await db.flush()
        return reservation

    @staticmethod
    async def cancel_for_workflow(
        db: AsyncSession,
        instance: WorkflowInstance,
        *,
        user_id: UUID | None = None,
    ) -> Reservation | None:
        reservation = await ReservationService._get_active_for_workflow(db, instance)
        if not reservation:
            return None
        await ReservationService.cancel(db, reservation, user_id=user_id)
        return reservation

    @staticmethod
    async def mark_converted_for_workflow(
        db: AsyncSession,
        instance: WorkflowInstance,
        *,
        user_id: UUID | None = None,
    ) -> Reservation | None:
        reservation = await ReservationService._get_active_for_workflow(db, instance)
        if not reservation:
            return None
        old_status = reservation.status
        reservation.status = ReservationService.CONVERTED_STATUS
        await AuditService.log(
            db,
            user_id=user_id,
            action='reservation.convert',
            entity_name='reservation',
            entity_id=reservation.id,
            old_values={'status': old_status},
            new_values={'status': ReservationService.CONVERTED_STATUS},
        )
        await db.flush()
        return reservation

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
        lot = await LotAllocationService.lock_lot(db, data.lot_id)
        if data.workflow_instance_id:
            raise WorkflowRuleViolationError(
                'Reservas do fluxo de venda são criadas automaticamente ao avançar o negócio'
            )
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
