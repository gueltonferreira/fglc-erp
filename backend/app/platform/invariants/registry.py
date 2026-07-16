"""Registry of operation → ordered invariant checks."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TypeAlias

from sqlalchemy.ext.asyncio import AsyncSession

from app.platform.invariants.checks import approvals as approval_checks
from app.platform.invariants.checks import contracts as contract_checks
from app.platform.invariants.checks import lots as lot_checks
from app.platform.invariants.checks import payments as payment_checks
from app.platform.invariants.checks import receipts as receipt_checks
from app.platform.invariants.checks import reservations as reservation_checks
from app.platform.invariants.checks import sales as sale_checks
from app.platform.invariants.context import InvariantContext
from app.platform.invariants.operations import InvariantOperation

CheckFn: TypeAlias = Callable[[AsyncSession, InvariantContext], Awaitable[None]]

OPERATION_CHECKS: dict[InvariantOperation, tuple[CheckFn, ...]] = {
    InvariantOperation.LOT_RESERVE: (
        lot_checks.assert_lot_reservable,
    ),
    InvariantOperation.LOT_LINK_SALE: (
        lot_checks.assert_lot_linkable_to_sale,
    ),
    InvariantOperation.LOT_MARK_SOLD: (
        lot_checks.assert_mark_sold_preconditions,
        lot_checks.assert_sold_lot_has_no_active_reservation,
    ),
    InvariantOperation.RESERVATION_CREATE: (
        reservation_checks.assert_reservation_create,
    ),
    InvariantOperation.RESERVATION_CANCEL: (
        reservation_checks.assert_reservation_cancel,
    ),
    InvariantOperation.SALE_START: (
        sale_checks.assert_sale_start,
    ),
    InvariantOperation.SALE_ADVANCE: (
        sale_checks.assert_sale_advance,
    ),
    InvariantOperation.CONTRACT_CREATE: (
        contract_checks.assert_contract_create,
    ),
    InvariantOperation.CONTRACT_ACTIVATE: (
        contract_checks.assert_contract_parties,
    ),
    InvariantOperation.CONTRACT_CANCEL: (
        contract_checks.assert_contract_parties,
    ),
    InvariantOperation.PAYMENT_REGISTER: (
        payment_checks.assert_payment_register,
    ),
    InvariantOperation.PAYMENT_REVERSE: (
        payment_checks.assert_payment_reverse,
    ),
    InvariantOperation.RECEIPT_ISSUE: (
        receipt_checks.assert_receipt_issue,
    ),
    InvariantOperation.RECEIPT_CANCEL: (
        receipt_checks.assert_receipt_cancel,
    ),
    InvariantOperation.APPROVAL_DECIDE: (
        approval_checks.assert_approval_decide,
    ),
}


def checks_for(operation: InvariantOperation) -> tuple[CheckFn, ...]:
    return OPERATION_CHECKS.get(operation, ())
