from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.post_sale.schemas.service import (
    DuatRequest,
    PostSalePaymentRegister,
    PostSaleServiceCreate,
    PostSaleServiceResponse,
    PostSaleServiceUpdate,
)
from app.modules.post_sale.services.service_manager import PostSaleServiceManager
from app.modules.workflow.api.errors import workflow_http_error
from app.modules.workflow.domain.exceptions import WorkflowError
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix='/post-sale/services', tags=['Serviços Pós-Venda'])


@router.get('', response_model=PaginatedResponse[PostSaleServiceResponse])
async def list_post_sale_services(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: str | None = None,
    service_type: str | None = None,
    _auth=Depends(require_permission(PermissionCode.SERVICES_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    items, total = await PostSaleServiceManager.list_services(
        db, skip=skip, limit=limit, status=status, service_type=service_type
    )
    return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)


@router.post('', response_model=PostSaleServiceResponse, status_code=201)
async def create_post_sale_service(
    payload: PostSaleServiceCreate,
    auth=Depends(require_permission(PermissionCode.SERVICES_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await PostSaleServiceManager.create(db, payload, user_id=auth.user.id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.post('/duat-request', response_model=PostSaleServiceResponse, status_code=201)
async def request_duat_service(
    payload: DuatRequest,
    auth=Depends(require_permission(PermissionCode.SERVICES_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await PostSaleServiceManager.request_duat(db, payload, user_id=auth.user.id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.patch('/{service_id}', response_model=PostSaleServiceResponse)
async def update_post_sale_service(
    service_id: UUID,
    payload: PostSaleServiceUpdate,
    auth=Depends(require_permission(PermissionCode.SERVICES_EDIT)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await PostSaleServiceManager.update(db, service_id, payload, user_id=auth.user.id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.post('/{service_id}/pay', response_model=PostSaleServiceResponse)
async def pay_post_sale_service(
    service_id: UUID,
    payload: PostSalePaymentRegister,
    auth=Depends(require_permission(PermissionCode.SERVICES_EDIT)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await PostSaleServiceManager.register_payment(
            db, service_id, payload, user_id=auth.user.id
        )
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.post('/{service_id}/close', response_model=PostSaleServiceResponse)
async def close_post_sale_service(
    service_id: UUID,
    auth=Depends(require_permission(PermissionCode.SERVICES_CLOSE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await PostSaleServiceManager.close_service(db, service_id, user_id=auth.user.id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc
