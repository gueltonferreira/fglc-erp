from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.lot import LotCreate, LotListResponse, LotUpdate
from app.services.lot_service import LotService

router = APIRouter(prefix='/lots', tags=['Lots'])


def _to_response(lot) -> LotListResponse:
    return LotListResponse(
        id=lot.id,
        development_id=lot.development_id,
        lot_number=lot.lot_number,
        block=lot.block,
        lot_type=lot.lot_type,
        width=lot.width,
        length=lot.length,
        area=lot.area,
        price=lot.price,
        status=lot.status,
        registry_number=lot.registry_number,
        coordinates=lot.coordinates,
        notes=lot.notes,
        created_at=lot.created_at,
        updated_at=lot.updated_at,
        development_name=lot.development.name if lot.development else None,
        development_code=lot.development.code if lot.development else None,
    )


@router.get('', response_model=PaginatedResponse[LotListResponse])
async def list_lots(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    search: str | None = Query(None, max_length=100),
    development_id: UUID | None = None,
    status: str | None = Query(None, max_length=30),
    _auth=Depends(require_permission(PermissionCode.LOTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    items, total = await LotService.list(
        db,
        skip=skip,
        limit=limit,
        search=search,
        development_id=development_id,
        status=status,
    )
    return PaginatedResponse(
        items=[_to_response(item) for item in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get('/{lot_id}', response_model=LotListResponse)
async def get_lot(
    lot_id: UUID,
    _auth=Depends(require_permission(PermissionCode.LOTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    lot = await LotService.get_by_id(db, lot_id)
    if not lot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Lote não encontrado')
    return _to_response(lot)


@router.post('', response_model=LotListResponse, status_code=status.HTTP_201_CREATED)
async def create_lot(
    payload: LotCreate,
    _auth=Depends(require_permission(PermissionCode.LOTS_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        lot = await LotService.create(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return _to_response(lot)


@router.patch('/{lot_id}', response_model=LotListResponse)
async def update_lot(
    lot_id: UUID,
    payload: LotUpdate,
    _auth=Depends(require_permission(PermissionCode.LOTS_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    lot = await LotService.get_by_id(db, lot_id)
    if not lot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Lote não encontrado')
    try:
        lot = await LotService.update(db, lot, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    return _to_response(lot)


@router.delete('/{lot_id}', response_model=MessageResponse)
async def delete_lot(
    lot_id: UUID,
    _auth=Depends(require_permission(PermissionCode.LOTS_DELETE)),
    db: AsyncSession = Depends(get_db),
):
    lot = await LotService.get_by_id(db, lot_id)
    if not lot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Lote não encontrado')
    try:
        await LotService.soft_delete(db, lot)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    return MessageResponse(message='Lote eliminado')
