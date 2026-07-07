from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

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
    WorkflowInstanceResponse,
)
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService

router = APIRouter(prefix='/workflow/sales', tags=['Workflow — Venda de Lote'])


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
    _auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_TRANSITION)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await SaleWorkflowService.link_entities(
            db,
            instance_id,
            client_id=payload.client_id,
            lot_id=payload.lot_id,
            development_id=payload.development_id,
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


@router.post('/{instance_id}/transition', response_model=WorkflowInstanceResponse)
async def transition_sale_workflow(
    instance_id: UUID,
    payload: SaleWorkflowTransition,
    auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_TRANSITION)),
    db: AsyncSession = Depends(get_db),
):
    if payload.to_state == 'cancelled':
        if PermissionCode.WORKFLOW_SALES_CANCEL not in auth.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail='Permissão de cancelamento necessária',
            )

    if SaleWorkflowService.requires_financial_permission(payload.to_state):
        if PermissionCode.WORKFLOW_SALES_TRANSITION_FINANCIAL not in auth.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail='Permissão financeira necessária para esta transição',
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
        raise workflow_http_error(exc) from exc
