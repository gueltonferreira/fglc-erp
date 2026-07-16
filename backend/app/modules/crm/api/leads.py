from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.data_scope import forbid_foreign_record, is_own_data_scoped
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.crm.schemas.lead import (
    LeadConvertResponse,
    LeadCreate,
    LeadResponse,
    LeadStatusUpdate,
    LeadUpdate,
    PipelineResponse,
)
from app.modules.crm.services.lead_service import LeadService
from app.schemas.common import MessageResponse, PaginatedResponse

router = APIRouter(prefix='/crm/leads', tags=['CRM — Leads'])


@router.get('/pipeline', response_model=PipelineResponse)
async def get_pipeline(
    owner_id: UUID | None = None,
    auth=Depends(require_permission(PermissionCode.LEADS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    scoped_owner = auth.user.id if is_own_data_scoped(auth) else owner_id
    columns, total = await LeadService.get_pipeline(db, owner_id=scoped_owner)
    return PipelineResponse(columns=columns, total=total)


@router.get('', response_model=PaginatedResponse[LeadResponse])
async def list_leads(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    search: str | None = Query(None, max_length=100),
    status: str | None = Query(None, max_length=30),
    owner_id: UUID | None = None,
    auth=Depends(require_permission(PermissionCode.LEADS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    scoped_owner = auth.user.id if is_own_data_scoped(auth) else owner_id
    items, total = await LeadService.list(
        db, skip=skip, limit=limit, search=search, status=status, owner_id=scoped_owner
    )
    return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)


@router.get('/{lead_id}', response_model=LeadResponse)
async def get_lead(
    lead_id: UUID,
    auth=Depends(require_permission(PermissionCode.LEADS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    lead = await LeadService.get_by_id(db, lead_id)
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Lead não encontrado')
    if is_own_data_scoped(auth) and lead.owner_id != auth.user.id:
        forbid_foreign_record('Acesso não autorizado a este lead')
    return await LeadService._enrich_lead(db, lead)


@router.post('', response_model=LeadResponse, status_code=status.HTTP_201_CREATED)
async def create_lead(
    payload: LeadCreate,
    auth=Depends(require_permission(PermissionCode.LEADS_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    lead = await LeadService.create(db, payload, owner_id=auth.user.id, user_id=auth.user.id)
    return await LeadService._enrich_lead(db, lead)


@router.patch('/{lead_id}', response_model=LeadResponse)
async def update_lead(
    lead_id: UUID,
    payload: LeadUpdate,
    auth=Depends(require_permission(PermissionCode.LEADS_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    lead = await LeadService.get_by_id(db, lead_id)
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Lead não encontrado')
    if is_own_data_scoped(auth) and lead.owner_id != auth.user.id:
        forbid_foreign_record('Acesso não autorizado a este lead')
    try:
        lead = await LeadService.update(db, lead, payload, user_id=auth.user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    return await LeadService._enrich_lead(db, lead)


@router.patch('/{lead_id}/status', response_model=LeadResponse)
async def update_lead_status(
    lead_id: UUID,
    payload: LeadStatusUpdate,
    auth=Depends(require_permission(PermissionCode.LEADS_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    lead = await LeadService.get_by_id(db, lead_id)
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Lead não encontrado')
    try:
        lead = await LeadService.update_status(db, lead, payload.status, payload.lost_reason, auth.user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    return await LeadService._enrich_lead(db, lead)


@router.post('/{lead_id}/convert', response_model=LeadConvertResponse)
async def convert_lead(
    lead_id: UUID,
    auth=Depends(require_permission(PermissionCode.LEADS_CONVERT)),
    db: AsyncSession = Depends(get_db),
):
    lead = await LeadService.get_by_id(db, lead_id)
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Lead não encontrado')
    lead = await LeadService.convert_to_client(db, lead, user_id=auth.user.id)
    enriched = await LeadService._enrich_lead(db, lead)
    if not lead.client_id:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail='Falha na conversão')
    return LeadConvertResponse(
        lead=enriched,
        client_id=lead.client_id,
        client_number=enriched.client_number or '',
        message='Lead convertido em cliente com sucesso',
    )


@router.delete('/{lead_id}', response_model=MessageResponse)
async def delete_lead(
    lead_id: UUID,
    auth=Depends(require_permission(PermissionCode.LEADS_DELETE)),
    db: AsyncSession = Depends(get_db),
):
    lead = await LeadService.get_by_id(db, lead_id)
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Lead não encontrado')
    try:
        await LeadService.soft_delete(db, lead, user_id=auth.user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return MessageResponse(message='Lead eliminado')
