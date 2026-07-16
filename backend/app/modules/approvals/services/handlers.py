"""Handlers de execução pós-aprovação — registados no HandlerRegistry."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.approvals import ApprovalRequest
from app.modules.approvals.constants import OperationCode
from app.modules.approvals.handler_registry import HandlerRegistry
from app.modules.finance.services.reversal_service import ReversalService
from app.modules.receipts.services.receipt_service import ReceiptService
from app.modules.reservations.services.reservation_service import ReservationService
from app.modules.sales.schemas.finance_inputs import PaymentReversalRequest
from app.modules.sales.services.contract_service import ContractService
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService


def _payload(request: ApprovalRequest) -> dict[str, Any]:
    return dict(request.payload or {})


async def handle_payment_reverse(
    db: AsyncSession,
    request: ApprovalRequest,
    actor_id: UUID,
) -> dict[str, Any]:
    data = _payload(request)
    reversal = PaymentReversalRequest(
        reason=str(data.get('reason') or request.notes or 'Aprovado'),
        partial_amount=data.get('partial_amount'),
    )
    payment = await ReversalService.reverse_payment(
        db, request.subject_id, reversal, user_id=actor_id
    )
    return {'payment_id': str(payment.id), 'status': payment.status}


async def handle_receipt_cancel(
    db: AsyncSession,
    request: ApprovalRequest,
    actor_id: UUID,
) -> dict[str, Any]:
    data = _payload(request)
    reason = str(data.get('reason') or request.notes or 'Aprovado')
    receipt = await ReceiptService.cancel(db, request.subject_id, reason, user_id=actor_id)
    return {'receipt_id': str(receipt.id), 'status': receipt.status}


async def handle_contract_cancel(
    db: AsyncSession,
    request: ApprovalRequest,
    actor_id: UUID,
) -> dict[str, Any]:
    contract = await ContractService.get_by_id(db, request.subject_id)
    if not contract:
        raise ValueError('Contrato não encontrado')
    await ContractService.cancel(db, contract, user_id=actor_id)
    return {'contract_id': str(contract.id), 'status': contract.status}


async def handle_reservation_cancel(
    db: AsyncSession,
    request: ApprovalRequest,
    actor_id: UUID,
) -> dict[str, Any]:
    reservation = await ReservationService.get_by_id(db, request.subject_id)
    if not reservation:
        raise ValueError('Reserva não encontrada')
    result = await ReservationService.cancel(db, reservation, user_id=actor_id)
    return {
        'reservation_id': str(getattr(result, 'id', request.subject_id)),
        'status': getattr(result, 'status', 'cancelled'),
    }


async def handle_sale_cancel(
    db: AsyncSession,
    request: ApprovalRequest,
    actor_id: UUID,
) -> dict[str, Any]:
    data = _payload(request)
    instance = await SaleWorkflowService.transition(
        db,
        request.subject_id,
        to_state=SaleLotState.CANCELLED,
        user_id=actor_id,
        observations=str(data.get('observations') or request.notes or 'Cancelamento aprovado'),
        document_ids=data.get('document_ids'),
        latitude=data.get('latitude'),
        longitude=data.get('longitude'),
        location_label=data.get('location_label'),
        metadata={**(data.get('metadata') or {}), 'actor_id': str(actor_id)},
    )
    return {
        'instance_id': str(instance.id),
        'state': str(instance.current_state),
    }


async def handle_discount_apply(
    db: AsyncSession,
    request: ApprovalRequest,
    actor_id: UUID,
) -> dict[str, Any]:
    data = _payload(request)
    operation = str(data.get('operation') or '')

    if operation == 'early_settlement':
        from app.modules.finance.services.early_settlement_service import EarlySettlementService
        from app.modules.sales.schemas.finance_inputs import EarlySettlementRequest

        settle_payload = EarlySettlementRequest(
            payment_method=str(data.get('payment_method') or 'cash'),
            bank_reference=data.get('bank_reference'),
            discount_amount=data.get('discount_amount') or 0,
            notes=data.get('notes'),
        )
        results = await EarlySettlementService.settle(
            db, request.subject_id, settle_payload, user_id=actor_id
        )
        return {
            'operation': operation,
            'payments': [str(p.id) for p, _ in results],
        }

    if operation == 'register_payment':
        from app.modules.sales.schemas.sale import PaymentRegister
        from app.modules.sales.services.payment_service import PaymentService

        contract_id = UUID(str(data['contract_id']))
        pay_payload = PaymentRegister(
            amount_paid=data.get('amount_paid') or 0,
            payment_method=data.get('payment_method'),
            bank_reference=data.get('bank_reference'),
            notes=data.get('notes'),
            allow_overpayment=bool(data.get('allow_overpayment') or False),
            discount_amount=data.get('discount_amount') or 0,
            allocation_target=data.get('allocation_target'),
        )
        payment, receipt = await PaymentService.register_payment(
            db,
            contract_id,
            request.subject_id,
            pay_payload,
            user_id=actor_id,
        )
        return {
            'operation': operation,
            'payment_id': str(payment.id),
            'receipt_id': str(receipt.id),
        }

    return {
        'authorized': True,
        'discount_pct': data.get('discount_pct'),
        'discount_amount': data.get('discount_amount'),
        'subject_type': request.subject_type,
        'subject_id': str(request.subject_id),
    }


async def handle_price_change(
    db: AsyncSession,
    request: ApprovalRequest,
    actor_id: UUID,
) -> dict[str, Any]:
    from decimal import Decimal

    from app.services.lot_service import LotService

    data = _payload(request)
    lot = await LotService.get_by_id(db, request.subject_id)
    if not lot:
        raise ValueError('Lote não encontrado')

    new_price = Decimal(str(data.get('new_price') or data.get('price')))
    lot.price = new_price

    pending_updates = data.get('updates') or {}
    for field in ('lot_number', 'block', 'lot_type', 'width', 'length', 'area', 'status',
                  'registry_number', 'notes'):
        if field in pending_updates and field != 'price':
            setattr(lot, field, pending_updates[field])

    await db.flush()
    return {
        'lot_id': str(lot.id),
        'old_price': data.get('old_price'),
        'new_price': str(lot.price),
    }


async def handle_payment_register(
    db: AsyncSession,
    request: ApprovalRequest,
    actor_id: UUID,
) -> dict[str, Any]:
    """Executa registo de pagamento após aprovação (payload completo no request)."""
    data = _payload(request)
    from app.modules.sales.schemas.sale import PaymentRegister
    from app.modules.sales.services.payment_service import PaymentService

    contract_id = UUID(str(data['contract_id']))
    pay_payload = PaymentRegister(
        amount_paid=data.get('amount_paid') or 0,
        payment_method=data.get('payment_method'),
        bank_reference=data.get('bank_reference'),
        notes=data.get('notes'),
        allow_overpayment=bool(data.get('allow_overpayment') or False),
        discount_amount=data.get('discount_amount') or 0,
        allocation_target=data.get('allocation_target'),
    )
    payment, receipt = await PaymentService.register_payment(
        db,
        contract_id,
        request.subject_id,
        pay_payload,
        user_id=actor_id,
    )
    return {
        'payment_id': str(payment.id),
        'receipt_id': str(receipt.id),
        'status': payment.status,
    }


async def handle_development_create(
    db: AsyncSession,
    request: ApprovalRequest,
    actor_id: UUID,
) -> dict[str, Any]:
    """Cria empreendimento apenas após aprovação PLATFORM_ADMIN."""
    data = _payload(request)
    from app.core.audit_service import AuditService
    from app.schemas.development import DevelopmentCreate
    from app.services.development_service import DevelopmentService

    create_payload = DevelopmentCreate.model_validate(data.get('development') or data)
    existing = await DevelopmentService.get_by_code(db, create_payload.code)
    if existing:
        raise ValueError(f'Código de empreendimento já existe: {create_payload.code}')

    development = await DevelopmentService.create(
        db,
        create_payload,
        via_approval_request_id=request.id,
        created_by_id=actor_id,
    )
    request.subject_id = development.id
    await AuditService.log(
        db,
        user_id=actor_id,
        action='development.create.executed',
        entity_name='development',
        entity_id=development.id,
        new_values={
            'code': development.code,
            'name': development.name,
            'approval_request_id': str(request.id),
            'reference_number': request.reference_number,
        },
    )
    return {
        'development_id': str(development.id),
        'code': development.code,
        'name': development.name,
    }


def register_approval_handlers() -> None:
    """Idempotente — seguro chamar no startup da app."""
    HandlerRegistry.register(OperationCode.PAYMENT_REVERSE, handle_payment_reverse)
    HandlerRegistry.register(OperationCode.RECEIPT_CANCEL, handle_receipt_cancel)
    HandlerRegistry.register(OperationCode.CONTRACT_CANCEL, handle_contract_cancel)
    HandlerRegistry.register(OperationCode.RESERVATION_CANCEL, handle_reservation_cancel)
    HandlerRegistry.register(OperationCode.SALE_CANCEL, handle_sale_cancel)
    HandlerRegistry.register(OperationCode.DISCOUNT_APPLY, handle_discount_apply)
    HandlerRegistry.register(OperationCode.PRICE_CHANGE, handle_price_change)
    HandlerRegistry.register(OperationCode.PAYMENT_REGISTER, handle_payment_register)
    HandlerRegistry.register(OperationCode.DEVELOPMENT_CREATE, handle_development_create)
