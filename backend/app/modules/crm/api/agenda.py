from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_authenticated_user, require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.crm.schemas.agenda import AgendaEventCreate, AgendaEventResponse, AgendaEventUpdate
from app.modules.crm.services.agenda_service import AgendaService
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix='/crm/agenda', tags=['CRM — Agenda'])


@router.get('', response_model=PaginatedResponse[AgendaEventResponse])
async def list_agenda(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
    lead_id: UUID | None = None,
    assigned_to_id: UUID | None = None,
    status: str | None = Query(None, max_length=30),
    _auth=Depends(require_permission(PermissionCode.CRM_AGENDA_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    items, total = await AgendaService.list(
        db, skip=skip, limit=limit, lead_id=lead_id, assigned_to_id=assigned_to_id, status=status
    )
    return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)


@router.post('', response_model=AgendaEventResponse, status_code=status.HTTP_201_CREATED)
async def create_agenda_event(
    payload: AgendaEventCreate,
    auth=Depends(require_permission(PermissionCode.CRM_AGENDA_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    event = await AgendaService.create(db, payload, created_by_id=auth.user.id)
    return AgendaService._to_response(event)


@router.patch('/{event_id}', response_model=AgendaEventResponse)
async def update_agenda_event(
    event_id: UUID,
    payload: AgendaEventUpdate,
    _auth=Depends(require_permission(PermissionCode.CRM_AGENDA_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    event = await AgendaService.get_by_id(db, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Evento não encontrado')
    event = await AgendaService.update(db, event, payload)
    return AgendaService._to_response(event)
