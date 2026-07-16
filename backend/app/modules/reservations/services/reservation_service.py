from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, or_, select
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
        from app.core.sequence import allocate_next_code

        year = datetime.now(UTC).year
        return await allocate_next_code(
            db,
            table='reservations',
            column='reservation_number',
            regex=r'^RES-([0-9]+)$',
            format_spec='RES-{n:04d}',
            lock_key=int(f'4{year}'),
        )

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
    async def get_for_workflow(db: AsyncSession, workflow_id: UUID) -> Reservation | None:
        result = await db.execute(
            select(Reservation)
            .where(
                Reservation.workflow_instance_id == workflow_id,
                Reservation.deleted_at.is_(None),
            )
            .order_by(Reservation.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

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
    async def _get_reversible_for_workflow(
        db: AsyncSession, instance: WorkflowInstance
    ) -> Reservation | None:
        """Reservation linked to workflow that can still be cancelled (active or converted)."""
        query = ReservationService._active(
            select(Reservation).where(
                Reservation.status.in_(
                    (
                        ReservationService.ACTIVE_STATUS,
                        ReservationService.CONVERTED_STATUS,
                    )
                ),
                Reservation.workflow_instance_id == instance.id,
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
        await ReservationService._generate_reservation_document(
            db, reservation, instance, lot=lot, user_id=seller_id or instance.owner_id
        )
        return reservation

    @staticmethod
    async def _generate_reservation_document(
        db: AsyncSession,
        reservation: Reservation,
        instance: WorkflowInstance,
        *,
        lot: Lot,
        user_id: UUID | None,
    ) -> None:
        """Gera PDF de comprovativo de reserva e regista na documentação da venda."""
        from datetime import date

        from app.core.simple_pdf import build_text_pdf
        from app.models.real_estate import Client, Development
        from app.modules.documentation.services.documentation_service import SaleDocumentationService

        client = await db.get(Client, reservation.client_id)
        development = await db.get(Development, lot.development_id)
        lines = [
            f'Reserva: {reservation.reservation_number}',
            f'Negócio: {instance.reference_number}',
            f'Cliente: {client.full_name if client else reservation.client_id}',
            f'Empreendimento: {development.name if development else "—"}',
            f'Lote: {lot.lot_number}' + (f' · Quadra {lot.block}' if lot.block else ''),
            f'Preço: {lot.price} MT',
            f'Estado do lote: reserved',
            f'Criada em: {reservation.created_at.isoformat() if reservation.created_at else date.today().isoformat()}',
        ]
        if reservation.valid_until:
            lines.append(f'Válida até: {reservation.valid_until}')
        if reservation.notes:
            lines.append(f'Notas: {reservation.notes}')

        pdf = build_text_pdf('Documento de Reserva — FGLC', lines)
        await SaleDocumentationService.register(
            db,
            instance.id,
            document_type='reservation',
            reference_number=reservation.reservation_number,
            issued_at=date.today(),
            notes='Gerado automaticamente na reserva do lote',
            file_name=f'{reservation.reservation_number}.pdf',
            file_content=pdf,
            mime_type='application/pdf',
            user_id=user_id,
        )

    @staticmethod
    async def cancel_for_workflow(
        db: AsyncSession,
        instance: WorkflowInstance,
        *,
        user_id: UUID | None = None,
    ) -> Reservation | None:
        reservation = await ReservationService._get_reversible_for_workflow(db, instance)
        if not reservation:
            return None
        await ReservationService.cancel(
            db, reservation, user_id=user_id, from_workflow=True
        )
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
        seller_id: UUID | None = None,
    ) -> tuple[list[ReservationResponse], int]:
        query = select(Reservation).order_by(Reservation.created_at.desc())
        query = ReservationService._active(query)
        if status:
            query = query.where(Reservation.status == status)
        if client_id:
            query = query.where(Reservation.client_id == client_id)
        if lot_id:
            query = query.where(Reservation.lot_id == lot_id)
        if seller_id:
            query = query.where(Reservation.seller_id == seller_id)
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
        from app.platform.invariants.compat import run_or_workflow
        from app.platform.invariants.context import InvariantContext
        from app.platform.invariants.engine import InvariantEngine
        from app.platform.invariants.operations import InvariantOperation

        lot = await LotAllocationService.lock_lot(db, data.lot_id)
        if data.workflow_instance_id:
            raise WorkflowRuleViolationError(
                'Reservas do fluxo de venda são criadas automaticamente ao avançar o negócio'
            )
        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.RESERVATION_CREATE,
                InvariantContext(
                    client_id=data.client_id,
                    lot_id=data.lot_id,
                    user_id=seller_id,
                ),
            )
        )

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
        from_workflow: bool = False,
        as_expired: bool = False,
    ) -> ReservationResponse:
        """Cancel (or expire) a reservation.

        If the reservation belongs to an open sale workflow, cancellation must go
        through that workflow — freeing the lot alone leaves employees stuck
        (status=available + active workflow → 409 on reserve).
        """
        allowed_statuses = (
            {ReservationService.ACTIVE_STATUS, ReservationService.CONVERTED_STATUS}
            if from_workflow
            else {ReservationService.ACTIVE_STATUS}
        )
        if reservation.status not in allowed_statuses:
            raise WorkflowRuleViolationError('Reserva não está activa')

        if reservation.workflow_instance_id and not from_workflow:
            from app.modules.workflow.definitions.sale_lot_states import (
                SALE_LOT_TERMINAL_STATES,
                SaleLotState,
            )
            from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService

            instance = await db.get(WorkflowInstance, reservation.workflow_instance_id)
            if (
                instance
                and instance.deleted_at is None
                and instance.current_state not in SALE_LOT_TERMINAL_STATES
            ):
                reason = (
                    'Reserva expirada'
                    if as_expired
                    else 'Cancelamento de reserva pelo operador'
                )
                await SaleWorkflowService.transition(
                    db,
                    instance.id,
                    to_state=SaleLotState.CANCELLED,
                    user_id=user_id,
                    observations=reason,
                )
                refreshed = await ReservationService.get_by_id(db, reservation.id)
                if refreshed:
                    return await ReservationService._to_response(db, refreshed)
                reservation = await db.get(Reservation, reservation.id) or reservation
                return await ReservationService._to_response(db, reservation)

        old_status = reservation.status
        reservation.status = 'expired' if as_expired else 'cancelled'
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
                # Never free a lot that still has an open sale workflow.
                from app.modules.workflow.services.lot_consistency import LotConsistencyService

                open_wfs = await LotConsistencyService.active_workflows_for_lot(db, lot.id)
                if not open_wfs:
                    lot.status = 'available'

        action = 'reservation.expire' if as_expired else 'reservation.cancel'
        await AuditService.log(
            db,
            user_id=user_id,
            action=action,
            entity_name='reservation',
            entity_id=reservation.id,
            old_values={'status': old_status},
            new_values={'status': reservation.status},
        )
        await db.flush()
        return await ReservationService._to_response(db, reservation)

    @staticmethod
    async def expire_overdue(
        db: AsyncSession,
        *,
        user_id: UUID | None = None,
    ) -> dict[str, int]:
        """Expire active reservations past valid_until; sync workflows/lots."""
        today = datetime.now(UTC).date()
        rows = (
            await db.execute(
                ReservationService._active(
                    select(Reservation).where(
                        Reservation.status == ReservationService.ACTIVE_STATUS,
                        Reservation.valid_until.isnot(None),
                        Reservation.valid_until < today,
                    )
                )
            )
        ).scalars().all()
        expired = 0
        for reservation in rows:
            await ReservationService.cancel(
                db, reservation, user_id=user_id, as_expired=True
            )
            expired += 1
        return {'expired': expired}
