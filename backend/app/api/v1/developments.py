from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.development import DevelopmentCreate, DevelopmentResponse, DevelopmentUpdate
from app.services.development_service import DevelopmentService

router = APIRouter(prefix='/developments', tags=['Developments'])


def _to_response(development, lots_count: int = 0) -> DevelopmentResponse:
    return DevelopmentResponse(
        id=development.id,
        code=development.code,
        name=development.name,
        description=development.description,
        address=development.address,
        city=development.city,
        province=development.province,
        country=development.country,
        total_area=development.total_area,
        status=development.status,
        start_date=development.start_date,
        expected_end_date=development.expected_end_date,
        is_active=development.is_active,
        created_at=development.created_at,
        updated_at=development.updated_at,
        lots_count=lots_count,
    )


@router.get('', response_model=PaginatedResponse[DevelopmentResponse])
async def list_developments(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    search: str | None = Query(None, max_length=100),
    _auth=Depends(require_permission(PermissionCode.DEVELOPMENTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    items, total = await DevelopmentService.list(db, skip=skip, limit=limit, search=search)
    response = []
    for item in items:
        lots_count = await DevelopmentService.count_lots(db, item.id)
        response.append(_to_response(item, lots_count))
    return PaginatedResponse(items=response, total=total, skip=skip, limit=limit)


@router.get('/{development_id}', response_model=DevelopmentResponse)
async def get_development(
    development_id: UUID,
    _auth=Depends(require_permission(PermissionCode.DEVELOPMENTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    development = await DevelopmentService.get_by_id(db, development_id)
    if not development:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Empreendimento não encontrado')
    lots_count = await DevelopmentService.count_lots(db, development.id)
    return _to_response(development, lots_count)


@router.post('', response_model=DevelopmentResponse, status_code=status.HTTP_201_CREATED)
async def create_development(
    payload: DevelopmentCreate,
    _auth=Depends(require_permission(PermissionCode.DEVELOPMENTS_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    existing = await DevelopmentService.get_by_code(db, payload.code)
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail='Código já existe')
    development = await DevelopmentService.create(db, payload)
    return _to_response(development, 0)


@router.patch('/{development_id}', response_model=DevelopmentResponse)
async def update_development(
    development_id: UUID,
    payload: DevelopmentUpdate,
    _auth=Depends(require_permission(PermissionCode.DEVELOPMENTS_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    development = await DevelopmentService.get_by_id(db, development_id)
    if not development:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Empreendimento não encontrado')
    if payload.code and payload.code != development.code:
        existing = await DevelopmentService.get_by_code(db, payload.code)
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail='Código já existe')
    development = await DevelopmentService.update(db, development, payload)
    lots_count = await DevelopmentService.count_lots(db, development.id)
    return _to_response(development, lots_count)


@router.delete('/{development_id}', response_model=MessageResponse)
async def delete_development(
    development_id: UUID,
    _auth=Depends(require_permission(PermissionCode.DEVELOPMENTS_DELETE)),
    db: AsyncSession = Depends(get_db),
):
    development = await DevelopmentService.get_by_id(db, development_id)
    if not development:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Empreendimento não encontrado')
    lots_count = await DevelopmentService.count_lots(db, development.id)
    if lots_count > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail='Não é possível eliminar empreendimento com lotes associados',
        )
    await DevelopmentService.soft_delete(db, development)
    return MessageResponse(message='Empreendimento eliminado')
