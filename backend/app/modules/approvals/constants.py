"""Constantes do Approval Engine."""

from enum import StrEnum


class OperationCode(StrEnum):
    RESERVATION_CANCEL = 'reservation.cancel'
    RESERVATION_CREATE = 'reservation.create'
    LEAD_CONVERT = 'lead.convert'
    CONTRACT_CREATE = 'contract.create'
    CONTRACT_CANCEL = 'contract.cancel'
    PAYMENT_REVERSE = 'payment.reverse'
    PAYMENT_REGISTER = 'payment.register'
    RECEIPT_CANCEL = 'receipt.cancel'
    SALE_CANCEL = 'sale.cancel'
    DISCOUNT_APPLY = 'discount.apply'
    PRICE_CHANGE = 'price.change'
    REFUND_CREATE = 'refund.create'
    OWNER_CHANGE = 'owner.change'
    DEVELOPMENT_CREATE = 'development.create'


class ApprovalStatus(StrEnum):
    PENDING = 'pending'
    APPROVED = 'approved'
    REJECTED = 'rejected'
    EXECUTED = 'executed'
    EXPIRED = 'expired'
    ESCALATED = 'escalated'
    CANCELLED = 'cancelled'


class StepStatus(StrEnum):
    WAITING = 'waiting'
    PENDING = 'pending'
    APPROVED = 'approved'
    REJECTED = 'rejected'
    SKIPPED = 'skipped'


class ResolverType(StrEnum):
    ROLE = 'role'
    USER = 'user'
    DEPARTMENT = 'department'
    PERMISSION = 'permission'


class ApprovalMode(StrEnum):
    SEQUENTIAL = 'sequential'
    PARALLEL = 'parallel'


class DecideAction(StrEnum):
    APPROVE = 'approve'
    REJECT = 'reject'


class GatewayStatus(StrEnum):
    AUTO_EXECUTED = 'AUTO_EXECUTED'
    PENDING = 'PENDING'
    DENIED = 'DENIED'


class NotificationEvent(StrEnum):
    REQUEST_CREATED = 'approval.request_created'
    DECISION = 'approval.decision'
    APPROVED = 'approval.approved'
    REJECTED = 'approval.rejected'
    EXECUTED = 'approval.executed'
    CANCELLED = 'approval.cancelled'
    ESCALATED = 'approval.escalated'


# Catálogo seed: code → (name, module, description)
OPERATION_CATALOG: list[dict[str, str]] = [
    {
        'code': OperationCode.RESERVATION_CANCEL,
        'name': 'Cancelar reserva',
        'module': 'reservations',
        'description': 'Cancelamento de reserva activa',
    },
    {
        'code': OperationCode.RESERVATION_CREATE,
        'name': 'Criar reserva',
        'module': 'reservations',
        'description': 'Criação de reserva (opcional)',
    },
    {
        'code': OperationCode.LEAD_CONVERT,
        'name': 'Converter lead',
        'module': 'crm',
        'description': 'Conversão de lead em cliente',
    },
    {
        'code': OperationCode.CONTRACT_CREATE,
        'name': 'Criar contrato',
        'module': 'contracts',
        'description': 'Criação de contrato (opcional)',
    },
    {
        'code': OperationCode.CONTRACT_CANCEL,
        'name': 'Cancelar contrato',
        'module': 'contracts',
        'description': 'Cancelamento de contrato',
    },
    {
        'code': OperationCode.PAYMENT_REVERSE,
        'name': 'Estornar pagamento',
        'module': 'finance',
        'description': 'Estorno de pagamento/prestação',
    },
    {
        'code': OperationCode.PAYMENT_REGISTER,
        'name': 'Registar pagamento',
        'module': 'finance',
        'description': 'Registo de pagamento com aprovação (política inactiva por omissão)',
    },
    {
        'code': OperationCode.RECEIPT_CANCEL,
        'name': 'Cancelar recibo',
        'module': 'receipts',
        'description': 'Cancelamento de recibo emitido',
    },
    {
        'code': OperationCode.SALE_CANCEL,
        'name': 'Cancelar venda',
        'module': 'workflow',
        'description': 'Cancelamento de fluxo de venda',
    },
    {
        'code': OperationCode.DISCOUNT_APPLY,
        'name': 'Aplicar desconto',
        'module': 'finance',
        'description': 'Aplicação de desconto comercial',
    },
    {
        'code': OperationCode.PRICE_CHANGE,
        'name': 'Alterar preço',
        'module': 'lots',
        'description': 'Alteração de preço de lote',
    },
    {
        'code': OperationCode.REFUND_CREATE,
        'name': 'Criar reembolso',
        'module': 'finance',
        'description': 'Criação de reembolso',
    },
    {
        'code': OperationCode.OWNER_CHANGE,
        'name': 'Alterar proprietário',
        'module': 'sales',
        'description': 'Alteração de proprietário/vendedor',
    },
    {
        'code': OperationCode.DEVELOPMENT_CREATE,
        'name': 'Criar empreendimento',
        'module': 'developments',
        'description': 'Criação de empreendimento — aprovação obrigatória Zentra (PLATFORM_ADMIN)',
    },
]

DEFAULT_ESCALATION_PATH_CODE = 'default_managerial'
DEFAULT_SLA_MINUTES = 240
