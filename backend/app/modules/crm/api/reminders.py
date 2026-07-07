from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_authenticated_user, require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.crm.schemas.reminder import ReminderCreate, ReminderResponse
from app.modules.crm.services.reminder_service import ReminderService
from app.schemas.common import MessageResponse, PaginatedResponse

router = APIRouter(prefix='/crm/reminders', tags=['CRM — Lembretes'])


@router.get('', response_model=PaginatedResponse[ReminderResponse])
async def list_reminders(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    pending_only: bool = False,
    auth=Depends(require_permission(PermissionCode.CRM_REMINDERS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    items, total = await ReminderService.list(
        db, skip=skip, limit=limit, user_id=auth.user.id, pending_only=pending_only
    )
    return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)


@router.post('', response_model=ReminderResponse, status_code=status.HTTP_201_CREATED)
async def create_reminder(
    payload: ReminderCreate,
    auth=Depends(require_permission(PermissionCode.CRM_REMINDERS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    reminder = await ReminderService.create(db, payload, created_by_id=auth.user.id)
    return ReminderService._to_response(reminder)


@router.post('/{reminder_id}/acknowledge', response_model=ReminderResponse)
async def acknowledge_reminder(
    reminder_id: UUID,
    auth=Depends(require_permission(PermissionCode.CRM_REMINDERS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    reminder = await ReminderService.get_by_id(db, reminder_id)
    if not reminder:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Lembrete não encontrado')
    if reminder.user_id != auth.user.id and not auth.user.is_superuser:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='Sem permissão')
    reminder = await ReminderService.acknowledge(db, reminder)
    return ReminderService._to_response(reminder)
