from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

import logging

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.workflow.api.errors import workflow_http_error
from app.modules.workflow.domain.exceptions import WorkflowError
from app.modules.workflow.schemas.workflow import (
    AllowedTransitionsResponse,
    SaleWorkflowLink,
    SaleWorkflowStart,
    SaleWorkflowTransition,
    WorkflowAdvanceRequest,
    WorkflowAdvanceResult,
    WorkflowAvailableLotsResponse,
    WorkflowCommandResponse,
    WorkflowInstanceResponse,
)
from app.modules.workflow.services.sale_workflow_engine import SaleWorkflowEngine
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService

router = APIRouter(prefix='/workflow/sales', tags=['Workflow — Venda de Lote'])

logger = logging.getLogger(__name__)


@router.post('', response_model=WorkflowInstanceResponse, status_code=status.HTTP_201_CREATED)
async def start_sale_workflow(
    payload: SaleWorkflowStart,
    auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await SaleWorkflowService.start(
            db,
            lead_id=payload.lead_id,
            user_id=auth.user.id,
            lot_id=payload.lot_id,
        )
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.get('/by-lead/{lead_id}', response_model=WorkflowInstanceResponse)
async def get_sale_workflow_by_lead(
    lead_id: UUID,
    _auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    result = await SaleWorkflowService.get_latest_by_lead(db, lead_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Nenhum fluxo de venda encontrado para este lead',
        )
    return result


@router.get('/{instance_id}/available-lots', response_model=WorkflowAvailableLotsResponse)
async def list_available_lots_for_sale_workflow(
    instance_id: UUID,
    q: str | None = Query(None, min_length=0, max_length=100, description='Pesquisa incremental de lotes'),
    limit: int = Query(20, ge=1, le=20),
    _auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await SaleWorkflowService.list_available_lots(
            db, instance_id, search=q, limit=limit
        )
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.get('/{instance_id}', response_model=WorkflowInstanceResponse)
async def get_sale_workflow(
    instance_id: UUID,
    _auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await SaleWorkflowService.get_by_id(db, instance_id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.patch('/{instance_id}/link', response_model=WorkflowInstanceResponse)
async def link_sale_workflow_entities(
    instance_id: UUID,
    payload: SaleWorkflowLink,
    auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_TRANSITION)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await SaleWorkflowService.link_entities(
            db,
            instance_id,
            client_id=payload.client_id,
            lot_id=payload.lot_id,
            development_id=payload.development_id,
            user_id=auth.user.id,
        )
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.get('/{instance_id}/transitions/allowed', response_model=AllowedTransitionsResponse)
async def get_allowed_transitions(
    instance_id: UUID,
    _auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await SaleWorkflowService.get_allowed_transitions(db, instance_id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.get('/{instance_id}/command', response_model=WorkflowCommandResponse)
async def get_workflow_command(
    instance_id: UUID,
    auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await SaleWorkflowEngine.get_command(
            db, instance_id, user_permissions=set(auth.permissions)
        )
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.post('/{instance_id}/advance', response_model=WorkflowAdvanceResult)
async def advance_sale_workflow(
    instance_id: UUID,
    payload: WorkflowAdvanceRequest,
    auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_TRANSITION)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await SaleWorkflowEngine.advance(
            db,
            instance_id,
            payload,
            user_id=auth.user.id,
            user_permissions=set(auth.permissions),
        )
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.post('/{instance_id}/transition', response_model=WorkflowInstanceResponse)
async def transition_sale_workflow(
    instance_id: UUID,
    payload: SaleWorkflowTransition,
    auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_TRANSITION)),
    db: AsyncSession = Depends(get_db),
):
    if payload.to_state != SaleLotState.CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Avanços do negócio devem ser feitos pelo endpoint /advance',
        )
    if PermissionCode.WORKFLOW_SALES_CANCEL not in auth.permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Permissão de cancelamento necessária',
        )

    try:
        return await SaleWorkflowService.transition(
            db,
            instance_id,
            to_state=payload.to_state,
            user_id=auth.user.id,
            observations=payload.observations,
            document_ids=payload.document_ids,
            latitude=payload.latitude,
            longitude=payload.longitude,
            location_label=payload.location_label,
            metadata=payload.metadata,
        )
    except WorkflowError as exc:
        logger.exception(
            "Workflow transition failed",
            extra={
                "instance_id": str(instance_id),
                "workflow_id": str(instance_id),
                "to_state": str(payload.to_state),
                "error_detail": str(exc),
            },
        )
        raise workflow_http_error(exc) from exc
