from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.data_scope import forbid_foreign_record, is_own_data_scoped
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.contracts.schemas.contract import (
    ContractCreateRequest,
    ContractDetailResponse,
    ContractListItem,
    ContractUpdate,
)
from app.modules.sales.services.contract_service import ContractService
from app.modules.workflow.api.errors import workflow_http_error
from app.modules.workflow.domain.exceptions import WorkflowError, WorkflowRuleViolationError
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix='/contracts', tags=['Contratos'])


@router.get('', response_model=PaginatedResponse[ContractListItem])
async def list_contracts(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: str | None = Query(None, max_length=30),
    search: str | None = Query(None, max_length=100),
    auth=Depends(require_permission(PermissionCode.CONTRACTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    seller_id = auth.user.id if is_own_data_scoped(auth) else None
    items, total = await ContractService.list_contracts(
        db, skip=skip, limit=limit, status=status, search=search, seller_id=seller_id
    )
    return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)


@router.post('', response_model=ContractDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_contract(
    payload: ContractCreateRequest,
    auth=Depends(require_permission(PermissionCode.CONTRACTS_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        contract = await ContractService.create_from_request(
            db, payload, seller_id=auth.user.id
        )
        return await ContractService.get_detail(db, contract.id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.get('/{contract_id}', response_model=ContractDetailResponse)
async def get_contract(
    contract_id: UUID,
    auth=Depends(require_permission(PermissionCode.CONTRACTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        contract = await ContractService.get_by_id(db, contract_id)
        if not contract:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Contrato não encontrado')
        if is_own_data_scoped(auth) and contract.seller_id != auth.user.id:
            forbid_foreign_record('Acesso não autorizado a este contrato')
        return await ContractService.get_detail(db, contract_id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.patch('/{contract_id}', response_model=ContractDetailResponse)
async def update_contract(
    contract_id: UUID,
    payload: ContractUpdate,
    auth=Depends(require_permission(PermissionCode.CONTRACTS_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    contract = await ContractService.get_by_id(db, contract_id)
    if not contract:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Contrato não encontrado')
    try:
        await ContractService.update_contract(
            db, contract, payload, user_id=auth.user.id
        )
        return await ContractService.get_detail(db, contract_id)
    except WorkflowRuleViolationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post('/{contract_id}/sign', response_model=ContractDetailResponse)
async def sign_contract(
    contract_id: UUID,
    auth=Depends(require_permission(PermissionCode.CONTRACTS_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    contract = await ContractService.get_by_id(db, contract_id)
    if not contract:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Contrato não encontrado')
    try:
        await ContractService.sign(db, contract, user_id=auth.user.id)
        return await ContractService.get_detail(db, contract_id)
    except WorkflowRuleViolationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post('/{contract_id}/activate', response_model=ContractDetailResponse)
async def activate_contract(
    contract_id: UUID,
    auth=Depends(require_permission(PermissionCode.CONTRACTS_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    contract = await ContractService.get_by_id(db, contract_id)
    if not contract:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Contrato não encontrado')
    try:
        await ContractService.activate(db, contract, user_id=auth.user.id)
        return await ContractService.get_detail(db, contract_id)
    except WorkflowRuleViolationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post('/{contract_id}/complete', response_model=ContractDetailResponse)
async def complete_contract(
    contract_id: UUID,
    auth=Depends(require_permission(PermissionCode.CONTRACTS_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    contract = await ContractService.get_by_id(db, contract_id)
    if not contract:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Contrato não encontrado')
    try:
        await ContractService.complete(db, contract, user_id=auth.user.id)
        return await ContractService.get_detail(db, contract_id)
    except WorkflowRuleViolationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post('/{contract_id}/cancel', response_model=ContractDetailResponse)
async def cancel_contract(
    contract_id: UUID,
    auth=Depends(require_permission(PermissionCode.CONTRACTS_CANCEL)),
    db: AsyncSession = Depends(get_db),
):
    from app.modules.approvals.constants import OperationCode
    from app.modules.approvals.http import (
        gateway_pending_response,
        is_auto_executed,
        is_pending,
        raise_if_gateway_denied,
    )
    from app.modules.approvals.services.gateway import ApprovalGateway

    contract = await ContractService.get_by_id(db, contract_id)
    if not contract:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Contrato não encontrado')
    try:
        gateway = await ApprovalGateway.submit(
            db,
            operation_code=OperationCode.CONTRACT_CANCEL,
            subject_type='contract',
            subject_id=contract_id,
            payload={},
            requested_by=auth.user,
        )
        raise_if_gateway_denied(gateway)
        if is_pending(gateway):
            await db.commit()
            return gateway_pending_response(gateway)
        if not is_auto_executed(gateway):
            raise HTTPException(status_code=500, detail='Estado de gateway inesperado')

        await ContractService.cancel(db, contract, user_id=auth.user.id)
        return await ContractService.get_detail(db, contract_id)
    except WorkflowRuleViolationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
