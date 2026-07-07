from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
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
    _auth=Depends(require_permission(PermissionCode.RESERVATIONS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    items, total = await ReservationService.list(
        db, skip=skip, limit=limit, status=status, client_id=client_id, lot_id=lot_id
    )
    return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)


@router.get('/{reservation_id}', response_model=ReservationResponse)
async def get_reservation(
    reservation_id: UUID,
    _auth=Depends(require_permission(PermissionCode.RESERVATIONS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    reservation = await ReservationService.get_by_id(db, reservation_id)
    if not reservation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Reserva não encontrada')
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


@router.post('/{reservation_id}/cancel', response_model=ReservationResponse)
async def cancel_reservation(
    reservation_id: UUID,
    auth=Depends(require_permission(PermissionCode.RESERVATIONS_CANCEL)),
    db: AsyncSession = Depends(get_db),
):
    reservation = await ReservationService.get_by_id(db, reservation_id)
    if not reservation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Reserva não encontrada')
    try:
        return await ReservationService.cancel(db, reservation, user_id=auth.user.id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc
