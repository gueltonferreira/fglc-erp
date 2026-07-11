from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_any_permission, require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.crm.schemas.follow_up import FollowUpCreate, FollowUpResponse, FollowUpUpdate
from app.modules.crm.services.follow_up_service import FollowUpService
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix='/crm/follow-ups', tags=['CRM — Follow-ups'])


@router.get('', response_model=PaginatedResponse[FollowUpResponse])
async def list_follow_ups(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    lead_id: UUID | None = None,
    status: str | None = Query(None, max_length=30),
    assigned_to_id: UUID | None = None,
    _auth=Depends(
        require_any_permission(
            PermissionCode.CRM_FOLLOW_UPS_VIEW,
            PermissionCode.CRM_FOLLOW_UPS_MANAGE,
        )
    ),
    db: AsyncSession = Depends(get_db),
):
    items, total = await FollowUpService.list(
        db, skip=skip, limit=limit, lead_id=lead_id, status=status, assigned_to_id=assigned_to_id
    )
    return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)


@router.post('', response_model=FollowUpResponse, status_code=status.HTTP_201_CREATED)
async def create_follow_up(
    payload: FollowUpCreate,
    auth=Depends(require_permission(PermissionCode.CRM_FOLLOW_UPS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        follow_up = await FollowUpService.create(db, payload, created_by_id=auth.user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return FollowUpService._to_response(follow_up, follow_up.lead.full_name if follow_up.lead else None)


@router.patch('/{follow_up_id}', response_model=FollowUpResponse)
async def update_follow_up(
    follow_up_id: UUID,
    payload: FollowUpUpdate,
    _auth=Depends(require_permission(PermissionCode.CRM_FOLLOW_UPS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    follow_up = await FollowUpService.get_by_id(db, follow_up_id)
    if not follow_up:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Follow-up não encontrado')
    follow_up = await FollowUpService.update(db, follow_up, payload)
    return FollowUpService._to_response(follow_up, follow_up.lead.full_name if follow_up.lead else None)
