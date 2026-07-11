from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.sales.schemas.sale import (
    ContractCreate,
    ContractResponse,
    ContractSummaryResponse,
    PaymentRegister,
    PaymentRegisterResponse,
    PaymentResponse,
    ReceiptResponse,
    SaleDetailResponse,
    SaleListResponse,
)
from app.modules.sales.services.contract_service import ContractService
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.sales.services.payment_service import PaymentService
from app.modules.sales.services.sale_service import SaleService
from app.modules.workflow.api.errors import workflow_http_error
from app.modules.workflow.domain.exceptions import WorkflowError, WorkflowRuleViolationError

router = APIRouter(prefix='/sales', tags=['Vendas'])


@router.get('', response_model=SaleListResponse)
async def list_sales(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    state: str | None = None,
    search: str | None = None,
    _auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    return await SaleService.list_sales(db, skip=skip, limit=limit, state=state, search=search)


@router.get('/{workflow_id}', response_model=SaleDetailResponse)
async def get_sale(
    workflow_id: UUID,
    _auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await SaleService.get_sale_detail(db, workflow_id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.post('/{workflow_id}/contract', response_model=ContractResponse, status_code=status.HTTP_201_CREATED)
async def create_sale_contract(
    workflow_id: UUID,
    payload: ContractCreate,
    _auth=Depends(require_permission(PermissionCode.CONTRACTS_CREATE)),
):
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail='Contrato deve ser criado via avanço do negócio (/workflow/sales/{id}/advance)',
    )


@router.get('/{workflow_id}/contract', response_model=ContractResponse)
async def get_sale_contract(
    workflow_id: UUID,
    _auth=Depends(require_permission(PermissionCode.CONTRACTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    contract = await SaleFinanceHelper.get_contract_by_workflow(db, workflow_id)
    if not contract:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Contrato não encontrado')
    return SaleService._contract_to_response(contract)


@router.get('/contracts/{contract_id}/payments', response_model=list[PaymentResponse])
async def list_contract_payments(
    contract_id: UUID,
    _auth=Depends(require_permission(PermissionCode.PAYMENTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    contract = await SaleFinanceHelper.get_contract_with_payments(db, contract_id)
    if not contract:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Contrato não encontrado')
    return [
        PaymentResponse.model_validate(p)
        for p in sorted(contract.payments, key=lambda x: (x.installment_number or 0, x.due_date))
        if p.deleted_at is None
    ]


@router.get('/contracts/{contract_id}/summary', response_model=ContractSummaryResponse)
async def get_contract_summary(
    contract_id: UUID,
    _auth=Depends(require_permission(PermissionCode.CONTRACTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    contract = await SaleFinanceHelper.get_contract_with_payments(db, contract_id)
    if not contract:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Contrato não encontrado')
    return SaleService._build_summary(contract)


@router.post(
    '/contracts/{contract_id}/payments/{payment_id}/pay',
    response_model=PaymentRegisterResponse,
)
async def register_payment(
    contract_id: UUID,
    payment_id: UUID,
    payload: PaymentRegister,
    auth=Depends(require_permission(PermissionCode.PAYMENTS_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        contract = await SaleFinanceHelper.get_contract_with_payments(db, contract_id)
        if not contract:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Contrato não encontrado')
        if contract.workflow_instance_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail='Pagamentos de negócios devem ser feitos via fluxo do negócio (/workflow/sales/{id}/advance)',
            )
        payment, receipt = await PaymentService.register_payment(
            db,
            contract_id,
            payment_id,
            payload,
            user_id=auth.user.id,
        )
        return PaymentRegisterResponse(
            payment=PaymentResponse.model_validate(payment),
            receipt=ReceiptResponse.model_validate(receipt),
        )
    except WorkflowRuleViolationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
