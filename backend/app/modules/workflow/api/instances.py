from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.workflow.api.errors import workflow_http_error
from app.modules.workflow.definitions.registry import WorkflowDefinitionRegistry
from app.modules.workflow.domain.exceptions import WorkflowError
from app.modules.workflow.schemas.workflow import (
    StartWorkflowRequest,
    TransitionWorkflowRequest,
    WorkflowDefinitionResponse,
    WorkflowInstanceResponse,
)
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.infrastructure.persistence import SqlAlchemyWorkflowRepository
from app.modules.workflow.services.sale_workflow_service import (
    SaleWorkflowService,
    WorkflowQueryService,
)

router = APIRouter(prefix='/workflow', tags=['Workflow Engine'])
_repository = SqlAlchemyWorkflowRepository()


@router.get('/definitions', response_model=list[str])
async def list_workflow_definitions(
    _auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_VIEW)),
):
    return WorkflowDefinitionRegistry.list_codes()


@router.get('/definitions/{workflow_type}', response_model=WorkflowDefinitionResponse)
async def get_workflow_definition(
    workflow_type: str,
    _auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_VIEW)),
):
    try:
        data = await WorkflowQueryService.get_definition(workflow_type)
        return WorkflowDefinitionResponse(**data)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post('/instances', response_model=WorkflowInstanceResponse, status_code=status.HTTP_201_CREATED)
async def start_workflow_instance(
    payload: StartWorkflowRequest,
    auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await WorkflowQueryService.start_generic(
            db,
            workflow_type=payload.workflow_type,
            subject_type=payload.subject_type,
            subject_id=payload.subject_id,
            user_id=auth.user.id,
            context=payload.context,
        )
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.get('/instances/{instance_id}', response_model=WorkflowInstanceResponse)
async def get_workflow_instance(
    instance_id: UUID,
    _auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await SaleWorkflowService.get_by_id(db, instance_id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.post('/instances/{instance_id}/transition', response_model=WorkflowInstanceResponse)
async def transition_workflow_instance(
    instance_id: UUID,
    payload: TransitionWorkflowRequest,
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

    instance = await _repository.get_by_id(db, instance_id)
    if instance and instance.workflow_type in {'sale_lot', 'sale'}:
        if payload.to_state != SaleLotState.CANCELLED:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail='Avanços de venda devem ser feitos via /workflow/sales/{id}/advance',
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
