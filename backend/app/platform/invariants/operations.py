"""Named operations guarded by the Business Invariants layer."""

from __future__ import annotations

from enum import StrEnum


class InvariantOperation(StrEnum):
    LOT_RESERVE = 'lot.reserve'
    LOT_LINK_SALE = 'lot.link_sale'
    LOT_MARK_SOLD = 'lot.mark_sold'
    RESERVATION_CREATE = 'reservation.create'
    RESERVATION_CANCEL = 'reservation.cancel'
    SALE_START = 'sale.start'
    SALE_ADVANCE = 'sale.advance'
    CONTRACT_CREATE = 'contract.create'
    CONTRACT_ACTIVATE = 'contract.activate'
    CONTRACT_CANCEL = 'contract.cancel'
    PAYMENT_REGISTER = 'payment.register'
    PAYMENT_REVERSE = 'payment.reverse'
    RECEIPT_ISSUE = 'receipt.issue'
    RECEIPT_CANCEL = 'receipt.cancel'
    APPROVAL_DECIDE = 'approval.decide'
