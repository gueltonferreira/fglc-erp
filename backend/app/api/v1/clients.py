from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.schemas.client import ClientCreate, ClientResponse, ClientUpdate
from app.schemas.common import MessageResponse, PaginatedResponse
from app.services.client_service import ClientService

router = APIRouter(prefix='/clients', tags=['Clients'])


@router.get('', response_model=PaginatedResponse[ClientResponse])
async def list_clients(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    search: str | None = Query(None, max_length=100),
    _auth=Depends(require_permission(PermissionCode.CLIENTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    items, total = await ClientService.list(db, skip=skip, limit=limit, search=search)
    return PaginatedResponse(
        items=[ClientResponse.model_validate(item) for item in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get('/{client_id}', response_model=ClientResponse)
async def get_client(
    client_id: UUID,
    _auth=Depends(require_permission(PermissionCode.CLIENTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    client = await ClientService.get_by_id(db, client_id)
    if not client:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Cliente não encontrado')
    return ClientResponse.model_validate(client)


@router.post('', response_model=ClientResponse, status_code=status.HTTP_201_CREATED)
async def create_client(
    payload: ClientCreate,
    auth=Depends(require_permission(PermissionCode.CLIENTS_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    existing = await ClientService.get_by_number(db, payload.client_number)
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail='Número de cliente já existe')
    client = await ClientService.create(db, payload, user_id=auth.user.id)
    return ClientResponse.model_validate(client)


@router.patch('/{client_id}', response_model=ClientResponse)
async def update_client(
    client_id: UUID,
    payload: ClientUpdate,
    auth=Depends(require_permission(PermissionCode.CLIENTS_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    client = await ClientService.get_by_id(db, client_id)
    if not client:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Cliente não encontrado')
    if payload.client_number and payload.client_number != client.client_number:
        existing = await ClientService.get_by_number(db, payload.client_number)
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail='Número de cliente já existe')
    client = await ClientService.update(db, client, payload, user_id=auth.user.id)
    return ClientResponse.model_validate(client)


@router.delete('/{client_id}', response_model=MessageResponse)
async def delete_client(
    client_id: UUID,
    auth=Depends(require_permission(PermissionCode.CLIENTS_DELETE)),
    db: AsyncSession = Depends(get_db),
):
    client = await ClientService.get_by_id(db, client_id)
    if not client:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Cliente não encontrado')
    await ClientService.soft_delete(db, client, user_id=auth.user.id)
    return MessageResponse(message='Cliente eliminado')
