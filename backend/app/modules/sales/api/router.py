from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.data_scope import forbid_foreign_record, is_own_data_scoped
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


def _assert_sale_access(auth, instance) -> None:
    if not is_own_data_scoped(auth):
        return
    if instance.owner_id != auth.user.id and instance.started_by_id != auth.user.id:
        forbid_foreign_record('Acesso não autorizado a este negócio')


def _assert_contract_access(auth, contract) -> None:
    if is_own_data_scoped(auth) and contract.seller_id != auth.user.id:
        forbid_foreign_record('Acesso não autorizado a este contrato')


@router.get('', response_model=SaleListResponse)
async def list_sales(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    state: str | None = None,
    search: str | None = None,
    auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    owner_id = auth.user.id if is_own_data_scoped(auth) else None
    return await SaleService.list_sales(
        db, skip=skip, limit=limit, state=state, search=search, owner_id=owner_id
    )


@router.get('/{workflow_id}', response_model=SaleDetailResponse)
async def get_sale(
    workflow_id: UUID,
    auth=Depends(require_permission(PermissionCode.WORKFLOW_SALES_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        instance = await SaleService.get_workflow_instance(db, workflow_id)
        _assert_sale_access(auth, instance)
        detail = await SaleService.get_sale_detail(db, workflow_id)
        if detail.contract is not None:
            from app.modules.sales.services.deal_price_service import DealPriceService
            from app.modules.sales.services.finance_helper import SaleFinanceHelper

            contract = await SaleFinanceHelper.get_contract_by_workflow(db, workflow_id)
            if contract is not None:
                meta = await DealPriceService.metadata_for_contract(
                    db, contract, user=auth.user, role_code=auth.role_code
                )
                detail.contract.can_change_price = meta['can_change_price']
                detail.contract.has_administrative_price_change = meta[
                    'has_administrative_price_change'
                ]
                detail.contract.price_version = meta['price_version']
                detail.contract.price_change_history = meta['price_change_history']
                detail.contract.lot_price = meta['lot_price']
                detail.contract.price_locked_after_payment = meta['price_locked_after_payment']
        return detail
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
    auth=Depends(require_permission(PermissionCode.CONTRACTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    contract = await SaleFinanceHelper.get_contract_by_workflow(db, workflow_id)
    if not contract:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Contrato não encontrado')
    _assert_contract_access(auth, contract)
    response = SaleService._contract_to_response(contract)
    from app.modules.sales.services.deal_price_service import DealPriceService

    meta = await DealPriceService.metadata_for_contract(
        db, contract, user=auth.user, role_code=auth.role_code
    )
    return response.model_copy(
        update={
            'can_change_price': meta['can_change_price'],
            'has_administrative_price_change': meta['has_administrative_price_change'],
            'price_version': meta['price_version'],
            'price_change_history': meta['price_change_history'],
            'lot_price': meta['lot_price'],
            'price_locked_after_payment': meta['price_locked_after_payment'],
        }
    )


@router.get('/contracts/{contract_id}/payments', response_model=list[PaymentResponse])
async def list_contract_payments(
    contract_id: UUID,
    auth=Depends(require_permission(PermissionCode.PAYMENTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    contract = await SaleFinanceHelper.get_contract_with_payments(db, contract_id)
    if not contract:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Contrato não encontrado')
    _assert_contract_access(auth, contract)
    return [
        PaymentResponse.model_validate(p)
        for p in sorted(contract.payments, key=lambda x: (x.installment_number or 0, x.due_date))
        if p.deleted_at is None
    ]


@router.get('/contracts/{contract_id}/summary', response_model=ContractSummaryResponse)
async def get_contract_summary(
    contract_id: UUID,
    auth=Depends(require_permission(PermissionCode.CONTRACTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    contract = await SaleFinanceHelper.get_contract_with_payments(db, contract_id)
    if not contract:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Contrato não encontrado')
    _assert_contract_access(auth, contract)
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
    from decimal import Decimal

    from app.modules.approvals.constants import OperationCode
    from app.modules.approvals.http import (
        gateway_pending_response,
        is_auto_executed,
        is_pending,
        raise_if_gateway_denied,
    )
    from app.modules.approvals.services.gateway import ApprovalGateway

    try:
        contract = await SaleFinanceHelper.get_contract_with_payments(db, contract_id)
        if not contract:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Contrato não encontrado')
        if contract.workflow_instance_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail='Pagamentos de negócios devem ser feitos via fluxo do negócio (/workflow/sales/{id}/advance)',
            )

        discount = Decimal(str(payload.discount_amount or 0))
        if discount > 0:
            target = next((p for p in (contract.payments or []) if p.id == payment_id), None)
            due = Decimal(str(target.amount_due or 0)) if target else Decimal('0')
            discount_pct = float((discount / due) * 100) if due > 0 else 0.0
            gateway = await ApprovalGateway.submit(
                db,
                operation_code=OperationCode.DISCOUNT_APPLY,
                subject_type='payment',
                subject_id=payment_id,
                payload={
                    'discount_amount': str(discount),
                    'discount_pct': discount_pct,
                    'contract_id': str(contract_id),
                    'operation': 'register_payment',
                    'amount_paid': str(payload.amount_paid),
                    'payment_method': payload.payment_method,
                    'bank_reference': payload.bank_reference,
                    'notes': payload.notes,
                    'allow_overpayment': payload.allow_overpayment,
                    'allocation_target': payload.allocation_target,
                },
                requested_by=auth.user,
                context={'discount_pct': discount_pct, 'amount': float(discount)},
                amount=discount,
                notes=payload.notes,
            )
            raise_if_gateway_denied(gateway)
            if is_pending(gateway):
                await db.commit()
                return gateway_pending_response(gateway)
            if not is_auto_executed(gateway):
                raise HTTPException(status_code=500, detail='Estado de gateway inesperado')

        pay_gateway = await ApprovalGateway.submit(
            db,
            operation_code=OperationCode.PAYMENT_REGISTER,
            subject_type='payment',
            subject_id=payment_id,
            payload={
                'contract_id': str(contract_id),
                'amount_paid': str(payload.amount_paid),
                'payment_method': payload.payment_method,
                'bank_reference': payload.bank_reference,
                'notes': payload.notes,
                'allow_overpayment': payload.allow_overpayment,
                'allocation_target': payload.allocation_target,
                'discount_amount': str(payload.discount_amount or 0),
            },
            requested_by=auth.user,
            metadata={'contract_id': str(contract_id)},
            context={'amount': float(payload.amount_paid or 0)},
            amount=payload.amount_paid,
            notes=payload.notes,
        )
        raise_if_gateway_denied(pay_gateway)
        if is_pending(pay_gateway):
            await db.commit()
            return gateway_pending_response(pay_gateway)
        if not is_auto_executed(pay_gateway):
            raise HTTPException(status_code=500, detail='Estado de gateway inesperado')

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
