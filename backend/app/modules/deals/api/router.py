"""API de Negócios (Deal) — facade sobre o fluxo de venda de lote."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.data_scope import forbid_foreign_record, is_own_data_scoped
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.sales.schemas.sale import SaleDetailResponse, SaleListResponse
from app.modules.sales.services.sale_service import SaleService
from app.modules.workflow.api.errors import workflow_http_error
from app.modules.workflow.domain.exceptions import WorkflowError

router = APIRouter(prefix='/deals', tags=['Negócios'])


@router.get('', response_model=SaleListResponse)
async def list_deals(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    state: str | None = None,
    search: str | None = None,
    auth=Depends(require_permission(PermissionCode.DEALS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    owner_id = auth.user.id if is_own_data_scoped(auth) else None
    return await SaleService.list_sales(
        db, skip=skip, limit=limit, state=state, search=search, owner_id=owner_id
    )


@router.get('/{deal_id}', response_model=SaleDetailResponse)
async def get_deal(
    deal_id: UUID,
    auth=Depends(require_permission(PermissionCode.DEALS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        instance = await SaleService.get_workflow_instance(db, deal_id)
        if is_own_data_scoped(auth) and instance.owner_id != auth.user.id and instance.started_by_id != auth.user.id:
            forbid_foreign_record('Acesso não autorizado a este negócio')
        return await SaleService.get_sale_detail(db, deal_id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc
