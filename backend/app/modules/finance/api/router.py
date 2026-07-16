from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.finance.schemas.dashboard import FinanceDashboardResponse
from app.modules.finance.schemas.receivable import (
    FinancialEventResponse,
    PlanSummaryResponse,
    ReceivableResponse,
)
from app.modules.finance.services.calculator import FinanceCalculator
from app.modules.finance.services.interest_engine import InterestEngine
from app.modules.finance.services.plan_service import PlanService
from app.modules.finance.services.receivable_service import ReceivableService
from app.modules.finance.services.renegotiation_service import RenegotiationService
from app.modules.finance.services.cash_service import CashService
from app.modules.finance.services.dashboard_service import FinanceDashboardService
from app.modules.finance.services.early_settlement_service import EarlySettlementService
from app.modules.finance.services.reversal_service import ReversalService
from app.modules.receipts.services.receipt_service import ReceiptService
from app.modules.sales.services.contract_service import ContractService
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.sales.schemas.finance_inputs import (
    CalendarGenerateRequest,
    CashSessionCloseRequest,
    CashSessionOpenRequest,
    CustomPlanRequest,
    EarlySettlementRequest,
    InstallmentMergeRequest,
    InstallmentSplitRequest,
    InstallmentUpdateRequest,
    PaymentReversalRequest,
    ReceiptCancelRequest,
    RenegotiationRequest,
)
from app.modules.sales.schemas.sale import PaymentRegisterResponse, PaymentResponse, ReceiptResponse
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError

router = APIRouter(prefix='/finance', tags=['Financeiro'])


@router.get('/dashboard', response_model=FinanceDashboardResponse)
async def finance_dashboard(
    auth=Depends(require_permission(PermissionCode.RECEIVABLES_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    from app.core.data_scope import assert_company_finance_access

    assert_company_finance_access(auth)
    return await FinanceDashboardService.get_dashboard(db)


@router.post('/cash/open')
async def open_cash(
    payload: CashSessionOpenRequest,
    auth=Depends(require_permission(PermissionCode.CASH_OPEN)),
    db: AsyncSession = Depends(get_db),
):
    try:
        session = await CashService.open_session(db, payload, user_id=auth.user.id)
        await db.commit()
        return {'id': str(session.id), 'status': session.status, 'opened_at': session.opened_at}
    except WorkflowRuleViolationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post('/cash/{session_id}/close')
async def close_cash(
    session_id: UUID,
    payload: CashSessionCloseRequest,
    auth=Depends(require_permission(PermissionCode.CASH_CLOSE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        session = await CashService.close_session(db, session_id, payload, user_id=auth.user.id)
        await db.commit()
        return {
            'id': str(session.id),
            'status': session.status,
            'expected_cash': str(session.expected_cash),
            'closing_balance': str(session.closing_balance),
        }
    except WorkflowRuleViolationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.get('/cash/current')
async def current_cash(
    _auth=Depends(require_permission(PermissionCode.CASH_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    session = await CashService.get_open_session(db)
    if not session:
        return None
    return {
        'id': str(session.id),
        'status': session.status,
        'opened_at': session.opened_at,
        'opening_balance': str(session.opening_balance),
    }


@router.post('/contracts/{contract_id}/early-settlement')
async def early_settlement(
    contract_id: UUID,
    payload: EarlySettlementRequest,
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
        discount = Decimal(str(payload.discount_amount or 0))
        # Estimar % sobre o unpaid do contrato (melhor esforço)
        contract = await SaleFinanceHelper.get_contract_with_payments(db, contract_id)
        unpaid = Decimal('0')
        if contract:
            for p in contract.payments or []:
                if getattr(p, 'deleted_at', None):
                    continue
                due = Decimal(str(p.amount_due or 0))
                paid = Decimal(str(p.amount_paid or 0))
                unpaid += max(due - paid, Decimal('0'))
        discount_pct = float((discount / unpaid) * 100) if unpaid > 0 else 0.0

        if discount > 0:
            gateway = await ApprovalGateway.submit(
                db,
                operation_code=OperationCode.DISCOUNT_APPLY,
                subject_type='contract',
                subject_id=contract_id,
                payload={
                    'discount_amount': str(discount),
                    'discount_pct': discount_pct,
                    'operation': 'early_settlement',
                    'payment_method': payload.payment_method,
                    'bank_reference': payload.bank_reference,
                    'notes': payload.notes,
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

        results = await EarlySettlementService.settle(
            db, contract_id, payload, user_id=auth.user.id
        )
        await db.commit()
        return [
            PaymentRegisterResponse(
                payment=PaymentResponse.model_validate(payment),
                receipt=ReceiptResponse.model_validate(receipt),
            )
            for payment, receipt in results
        ]
    except WorkflowRuleViolationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post('/payments/{payment_id}/reverse', response_model=PaymentResponse)
async def reverse_payment(
    payment_id: UUID,
    payload: PaymentReversalRequest,
    auth=Depends(require_permission(PermissionCode.PAYMENTS_REVERSE)),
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

    try:
        gateway = await ApprovalGateway.submit(
            db,
            operation_code=OperationCode.PAYMENT_REVERSE,
            subject_type='payment',
            subject_id=payment_id,
            payload={
                'reason': payload.reason,
                'partial_amount': (
                    str(payload.partial_amount) if payload.partial_amount is not None else None
                ),
            },
            requested_by=auth.user,
            notes=payload.reason,
        )
        raise_if_gateway_denied(gateway)
        if is_pending(gateway):
            await db.commit()
            return gateway_pending_response(gateway)
        if not is_auto_executed(gateway):
            raise HTTPException(status_code=500, detail='Estado de gateway inesperado')

        payment = await ReversalService.reverse_payment(
            db, payment_id, payload, user_id=auth.user.id
        )
        await db.commit()
        return PaymentResponse.model_validate(payment)
    except WorkflowRuleViolationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post('/receipts/{receipt_id}/cancel')
async def cancel_receipt(
    receipt_id: UUID,
    payload: ReceiptCancelRequest,
    auth=Depends(require_permission(PermissionCode.RECEIPTS_CANCEL)),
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

    try:
        gateway = await ApprovalGateway.submit(
            db,
            operation_code=OperationCode.RECEIPT_CANCEL,
            subject_type='receipt',
            subject_id=receipt_id,
            payload={'reason': payload.reason},
            requested_by=auth.user,
            notes=payload.reason,
        )
        raise_if_gateway_denied(gateway)
        if is_pending(gateway):
            await db.commit()
            return gateway_pending_response(gateway)
        if not is_auto_executed(gateway):
            raise HTTPException(status_code=500, detail='Estado de gateway inesperado')

        receipt = await ReceiptService.cancel(db, receipt_id, payload.reason, user_id=auth.user.id)
        await db.commit()
        return {'id': str(receipt.id), 'status': receipt.status}
    except WorkflowRuleViolationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


def _receivable_response(r, payment=None) -> ReceivableResponse:
    from datetime import date
    from decimal import Decimal

    days = max((date.today() - r.due_date).days, 0) if r.due_date < date.today() else 0
    return ReceivableResponse(
        id=r.id,
        reference_number=r.reference_number,
        contract_id=r.contract_id,
        payment_id=r.payment_id,
        principal_balance=r.principal_balance,
        interest_balance=r.interest_balance,
        penalty_balance=r.penalty_balance,
        discount_amount=r.discount_amount,
        total_balance=ReceivableService.total_balance(r),
        due_date=r.due_date,
        origin=r.origin,
        status=r.status,
        days_overdue=days,
        payment_number=payment.payment_number if payment else None,
        installment_number=payment.installment_number if payment else None,
    )


@router.get('/contracts/{contract_id}/receivables', response_model=list[ReceivableResponse])
async def list_receivables(
    contract_id: UUID,
    auth=Depends(require_permission(PermissionCode.RECEIVABLES_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    from app.core.data_scope import forbid_foreign_record, is_own_data_scoped

    contract = await SaleFinanceHelper.get_contract_with_payments(db, contract_id)
    if not contract:
        raise HTTPException(status_code=404, detail='Contrato não encontrado')
    if is_own_data_scoped(auth) and contract.seller_id != auth.user.id:
        forbid_foreign_record('Acesso não autorizado a este contrato')
    payments_by_id = {p.id: p for p in contract.payments}
    rows = await ReceivableService.list_open_for_contract(db, contract_id)
    return [_receivable_response(r, payments_by_id.get(r.payment_id)) for r in rows]


@router.get('/contracts/{contract_id}/plan-summary', response_model=PlanSummaryResponse)
async def plan_summary(
    contract_id: UUID,
    _auth=Depends(require_permission(PermissionCode.CONTRACTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    contract = await SaleFinanceHelper.get_contract_with_payments(db, contract_id)
    if not contract:
        raise HTTPException(status_code=404, detail='Contrato não encontrado')
    return PlanSummaryResponse(**PlanService.plan_summary(contract))


@router.put('/contracts/{contract_id}/plan')
async def apply_custom_plan(
    contract_id: UUID,
    payload: CustomPlanRequest,
    auth=Depends(require_permission(PermissionCode.CONTRACTS_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    contract = await SaleFinanceHelper.get_contract_with_payments(db, contract_id)
    if not contract:
        raise HTTPException(status_code=404, detail='Contrato não encontrado')
    try:
        items = [i.model_dump() for i in payload.items]
        created = await PlanService.apply_custom_plan(
            db,
            contract,
            items,
            user_id=auth.user.id,
            replace_future_only=payload.replace_future_only,
        )
        await db.commit()
        return {'created': len(created)}
    except WorkflowRuleViolationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post('/contracts/{contract_id}/plan/suggest')
async def suggest_plan(
    contract_id: UUID,
    payload: CalendarGenerateRequest,
    _auth=Depends(require_permission(PermissionCode.CONTRACTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    from decimal import Decimal

    contract = await ContractService.get_by_id(db, contract_id)
    if not contract:
        raise HTTPException(status_code=404, detail='Contrato não encontrado')
    start = payload.start_date or contract.contract_date
    plan = PlanService.suggest_equal_plan(
        total_amount=Decimal(str(contract.total_amount)),
        down_payment=Decimal(str(contract.down_payment)),
        installment_count=payload.installment_count,
        contract_date=start,
        frequency=payload.frequency,
    )
    return plan


@router.patch('/payments/{payment_id}/installment', response_model=PaymentResponse)
async def update_installment(
    payment_id: UUID,
    payload: InstallmentUpdateRequest,
    auth=Depends(require_permission(PermissionCode.CONTRACTS_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import select

    from app.models.real_estate import Payment

    payment = (
        await db.execute(select(Payment).where(Payment.id == payment_id, Payment.deleted_at.is_(None)))
    ).scalar_one_or_none()
    if not payment:
        raise HTTPException(status_code=404, detail='Prestação não encontrada')
    try:
        updated = await PlanService.update_installment(
            db,
            payment,
            amount_due=payload.amount_due,
            due_date=payload.due_date,
            notes=payload.notes,
            user_id=auth.user.id,
        )
        await db.commit()
        return PaymentResponse.model_validate(updated)
    except WorkflowRuleViolationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post('/contracts/{contract_id}/renegotiate')
async def renegotiate_plan(
    contract_id: UUID,
    payload: RenegotiationRequest,
    auth=Depends(require_permission(PermissionCode.CONTRACTS_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    contract = await SaleFinanceHelper.get_contract_with_payments(db, contract_id)
    if not contract:
        raise HTTPException(status_code=404, detail='Contrato não encontrado')
    try:
        items = [i.model_dump() for i in payload.items]
        created = await RenegotiationService.renegotiate_balance(
            db, contract, new_items=items, user_id=auth.user.id, reason=payload.reason
        )
        await db.commit()
        return {'created': len(created)}
    except WorkflowRuleViolationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
