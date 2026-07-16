from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.schemas.audit import AuditLogResponse
from app.schemas.common import PaginatedResponse
from app.services.audit_query_service import AuditQueryService

router = APIRouter(prefix='/audit', tags=['Auditoria'])


@router.get('', response_model=PaginatedResponse[AuditLogResponse])
async def list_audit_logs(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    entity_name: str | None = Query(None, max_length=120),
    entity_id: UUID | None = None,
    action: str | None = Query(None, max_length=80),
    _auth=Depends(require_permission(PermissionCode.AUDIT_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    items, total = await AuditQueryService.list(
        db,
        skip=skip,
        limit=limit,
        entity_name=entity_name,
        entity_id=entity_id,
        action=action,
    )
    return PaginatedResponse(
        items=[
            AuditLogResponse(
                id=item.id,
                user_id=item.user_id,
                user_name=item.user.full_name if item.user else None,
                action=item.action,
                entity_name=item.entity_name,
                entity_id=item.entity_id,
                old_values=item.old_values,
                new_values=item.new_values,
                created_at=item.created_at,
            )
            for item in items
        ],
        total=total,
        skip=skip,
        limit=limit,
    )
