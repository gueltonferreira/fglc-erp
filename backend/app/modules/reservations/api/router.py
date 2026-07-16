from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.data_scope import forbid_foreign_record, is_own_data_scoped
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.reservations.schemas.reservation import ReservationCreate, ReservationResponse
from app.modules.reservations.services.reservation_service import ReservationService
from app.modules.workflow.api.errors import workflow_http_error
from app.modules.workflow.domain.exceptions import WorkflowError
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix='/reservations', tags=['Reservas'])


@router.get('', response_model=PaginatedResponse[ReservationResponse])
async def list_reservations(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: str | None = None,
    client_id: UUID | None = None,
    lot_id: UUID | None = None,
    auth=Depends(require_permission(PermissionCode.RESERVATIONS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    seller_id = auth.user.id if is_own_data_scoped(auth) else None
    items, total = await ReservationService.list(
        db,
        skip=skip,
        limit=limit,
        status=status,
        client_id=client_id,
        lot_id=lot_id,
        seller_id=seller_id,
    )
    return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)


@router.get('/{reservation_id}', response_model=ReservationResponse)
async def get_reservation(
    reservation_id: UUID,
    auth=Depends(require_permission(PermissionCode.RESERVATIONS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    reservation = await ReservationService.get_by_id(db, reservation_id)
    if not reservation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Reserva não encontrada')
    if is_own_data_scoped(auth) and reservation.seller_id != auth.user.id:
        forbid_foreign_record('Acesso não autorizado a esta reserva')
    return await ReservationService._to_response(db, reservation)


@router.post('', response_model=ReservationResponse, status_code=status.HTTP_201_CREATED)
async def create_reservation(
    payload: ReservationCreate,
    auth=Depends(require_permission(PermissionCode.RESERVATIONS_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await ReservationService.create(db, payload, seller_id=auth.user.id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.post('/process-expirations')
async def process_reservation_expirations(
    auth=Depends(require_permission(PermissionCode.RESERVATIONS_CANCEL)),
    db: AsyncSession = Depends(get_db),
):
    """Expire reservas activas com valid_until ultrapassado (processo de negócio)."""
    try:
        result = await ReservationService.expire_overdue(db, user_id=auth.user.id)
        await db.commit()
        return result
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.post('/{reservation_id}/cancel', response_model=ReservationResponse)
async def cancel_reservation(
    reservation_id: UUID,
    auth=Depends(require_permission(PermissionCode.RESERVATIONS_CANCEL)),
    db: AsyncSession = Depends(get_db),
):
    from app.modules.approvals.constants import OperationCode
    from app.modules.approvals.http import (
        gateway_pending_response,
        is_auto_executed,
        is_pending,
        raise_if_gateway_denied,
    )
    from app.modules.approvals.services.gateway import ApprovalGateway

    reservation = await ReservationService.get_by_id(db, reservation_id)
    if not reservation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Reserva não encontrada')
    try:
        gateway = await ApprovalGateway.submit(
            db,
            operation_code=OperationCode.RESERVATION_CANCEL,
            subject_type='reservation',
            subject_id=reservation_id,
            payload={},
            requested_by=auth.user,
        )
        raise_if_gateway_denied(gateway)
        if is_pending(gateway):
            await db.commit()
            return gateway_pending_response(gateway)
        if not is_auto_executed(gateway):
            raise HTTPException(status_code=500, detail='Estado de gateway inesperado')

        return await ReservationService.cancel(db, reservation, user_id=auth.user.id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc
