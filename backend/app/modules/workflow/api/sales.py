from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

import logging

from app.api.deps import require_any_permission, require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.finance_tasks.schemas import FinanceTaskCreateHandoff, FinanceTaskResponse
from app.modules.finance_tasks.services import FinanceTaskService
from app.modules.workflow.api.errors import workflow_http_error
from app.modules.workflow.domain.exceptions import WorkflowError
from app.modules.workflow.schemas.workflow import (
    AllowedTransitionsResponse,
    ReserveFromLotRequest,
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


@router.post('/reserve-from-lot', response_model=WorkflowInstanceResponse, status_code=status.HTTP_201_CREATED)
async def reserve_from_lot(
    payload: ReserveFromLotRequest,
    auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    """Seleccionar lote no mapa → criar/seleccionar cliente → reservar."""
    try:
        result = await SaleWorkflowService.reserve_from_lot(
            db,
            lot_id=payload.lot_id,
            user_id=auth.user.id,
            user_permissions=set(auth.permissions),
            client_id=payload.client_id,
            full_name=payload.full_name,
            email=payload.email,
            phone=payload.phone,
            notes=payload.notes,
        )
        await db.commit()
        return result
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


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
    auth=Depends(
        require_any_permission(
            PermissionCode.WORKFLOW_SALES_TRANSITION,
            PermissionCode.WORKFLOW_SALES_TRANSITION_FINANCIAL,
        )
    ),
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


@router.post(
    '/{instance_id}/entrada-handoff',
    response_model=FinanceTaskResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_entrada_finance_handoff(
    instance_id: UUID,
    payload: FinanceTaskCreateHandoff,
    auth=Depends(require_permission(PermissionCode.FINANCE_TASKS_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    """Sales generates Finance Task Code and waits for Cashier confirmation."""
    try:
        result = await FinanceTaskService.create_entrada_handoff(
            db,
            workflow_id=instance_id,
            payload=payload,
            user_id=auth.user.id,
        )
        await db.commit()
        return result
    except WorkflowError as exc:
        await db.rollback()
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

    from app.modules.approvals.constants import OperationCode
    from app.modules.approvals.http import (
        gateway_pending_response,
        is_auto_executed,
        is_pending,
        raise_if_gateway_denied,
    )
    from app.modules.approvals.services.gateway import ApprovalGateway

    try:
        gateway = await ApprovalGateway.submit(
            db,
            operation_code=OperationCode.SALE_CANCEL,
            subject_type='workflow_instance',
            subject_id=instance_id,
            payload={
                'observations': payload.observations,
                'document_ids': (
                    [str(d) for d in payload.document_ids] if payload.document_ids else None
                ),
                'latitude': payload.latitude,
                'longitude': payload.longitude,
                'location_label': payload.location_label,
                'metadata': payload.metadata,
            },
            requested_by=auth.user,
            notes=payload.observations,
        )
        raise_if_gateway_denied(gateway)
        if is_pending(gateway):
            await db.commit()
            return gateway_pending_response(gateway)
        if not is_auto_executed(gateway):
            raise HTTPException(status_code=500, detail='Estado de gateway inesperado')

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
            metadata={
                **(payload.metadata or {}),
                'actor_id': str(auth.user.id),
            },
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
