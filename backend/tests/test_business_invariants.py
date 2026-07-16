"""Regression + integration tests for the Business Invariants layer."""

from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.real_estate import Client, Contract, Lot, Payment, Receipt, Reservation
from app.models.workflow import WorkflowInstance
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.domain.exceptions import (
    WorkflowConflictError,
    WorkflowRuleViolationError,
)
from app.platform.invariants.compat import run_or_workflow
from app.platform.invariants.context import InvariantContext
from app.platform.invariants.engine import InvariantEngine
from app.platform.invariants.exceptions import BusinessInvariantError
from app.platform.invariants.operations import InvariantOperation
from app.platform.tenancy.context import tenant_context
from app.platform.tenancy.service import ensure_default_tenant, tenant_to_context


@pytest.fixture
async def tenant_db():
    async with AsyncSessionLocal() as db:
        tenant = await ensure_default_tenant(db)
        await db.commit()
    with tenant_context(tenant_to_context(tenant)):
        async with AsyncSessionLocal() as db:
            yield db
            await db.rollback()


async def _free_lot(db) -> Lot:
    lots = (
        await db.execute(
            select(Lot).where(Lot.status == 'available', Lot.deleted_at.is_(None)).limit(20)
        )
    ).scalars().all()
    for lot in lots:
        open_wf = (
            await db.execute(
                select(WorkflowInstance.id).where(
                    WorkflowInstance.lot_id == lot.id,
                    WorkflowInstance.deleted_at.is_(None),
                    WorkflowInstance.current_state.notin_(
                        (SaleLotState.COMPLETED, SaleLotState.CANCELLED)
                    ),
                )
            )
        ).scalar_one_or_none()
        if not open_wf:
            return lot
    pytest.skip('no free lot')


@pytest.mark.asyncio
async def test_reject_reservation_on_sold_lot(tenant_db):
    db = tenant_db
    lot = (
        await db.execute(select(Lot).where(Lot.status == 'sold', Lot.deleted_at.is_(None)).limit(1))
    ).scalar_one_or_none()
    if not lot:
        pytest.skip('no sold lot')
    client = (
        await db.execute(select(Client).where(Client.deleted_at.is_(None)).limit(1))
    ).scalar_one_or_none()
    if not client:
        pytest.skip('no client')
    with pytest.raises((BusinessInvariantError, WorkflowRuleViolationError, WorkflowConflictError)):
        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.RESERVATION_CREATE,
                InvariantContext(lot_id=lot.id, client_id=client.id),
            )
        )


@pytest.mark.asyncio
async def test_reject_sale_start_on_sold_lot(tenant_db):
    db = tenant_db
    lot = (
        await db.execute(select(Lot).where(Lot.status == 'sold', Lot.deleted_at.is_(None)).limit(1))
    ).scalar_one_or_none()
    if not lot:
        pytest.skip('no sold lot')
    with pytest.raises((BusinessInvariantError, WorkflowConflictError, WorkflowRuleViolationError)):
        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.SALE_START,
                InvariantContext(lot_id=lot.id),
            )
        )


@pytest.mark.asyncio
async def test_reject_second_active_reservation(tenant_db):
    db = tenant_db
    lot = await _free_lot(db)
    client = (
        await db.execute(select(Client).where(Client.deleted_at.is_(None)).limit(1))
    ).scalar_one_or_none()
    if not client:
        pytest.skip('no client')
    res = Reservation(
        reservation_number=f'RES-T{uuid4().hex[:6]}',
        client_id=client.id,
        lot_id=lot.id,
        status='active',
    )
    db.add(res)
    lot.status = 'reserved'
    await db.flush()
    with pytest.raises((BusinessInvariantError, WorkflowRuleViolationError, WorkflowConflictError)):
        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.LOT_RESERVE,
                InvariantContext(lot_id=lot.id),
            )
        )


@pytest.mark.asyncio
async def test_reject_available_with_active_reservation_invariant(tenant_db):
    db = tenant_db
    from app.platform.invariants.checks import lots as lot_checks

    lot = await _free_lot(db)
    client = (
        await db.execute(select(Client).where(Client.deleted_at.is_(None)).limit(1))
    ).scalar_one_or_none()
    if not client:
        pytest.skip('no client')
    db.add(
        Reservation(
            reservation_number=f'RES-T{uuid4().hex[:6]}',
            client_id=client.id,
            lot_id=lot.id,
            status='active',
        )
    )
    lot.status = 'available'  # impossible
    await db.flush()
    with pytest.raises(BusinessInvariantError) as exc:
        await lot_checks.assert_no_available_with_active_reservation(
            db, InvariantContext(lot_id=lot.id)
        )
    assert exc.value.code == 'lot.available_with_active_reservation'


@pytest.mark.asyncio
async def test_reject_contract_without_client(tenant_db):
    db = tenant_db
    lot = await _free_lot(db)
    with pytest.raises((BusinessInvariantError, WorkflowRuleViolationError)):
        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.CONTRACT_CREATE,
                InvariantContext(lot_id=lot.id, client_id=uuid4()),
            )
        )


@pytest.mark.asyncio
async def test_reject_contract_without_lot(tenant_db):
    db = tenant_db
    client = (
        await db.execute(select(Client).where(Client.deleted_at.is_(None)).limit(1))
    ).scalar_one_or_none()
    if not client:
        pytest.skip('no client')
    with pytest.raises((BusinessInvariantError, WorkflowRuleViolationError)):
        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.CONTRACT_CREATE,
                InvariantContext(lot_id=uuid4(), client_id=client.id),
            )
        )


@pytest.mark.asyncio
async def test_reject_payment_without_payment_row(tenant_db):
    db = tenant_db
    with pytest.raises((BusinessInvariantError, WorkflowRuleViolationError)):
        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.PAYMENT_REGISTER,
                InvariantContext(payment_id=uuid4(), amount=Decimal('100')),
            )
        )


@pytest.mark.asyncio
async def test_reject_negative_payment_amount(tenant_db):
    db = tenant_db
    payment = (
        await db.execute(
            select(Payment).where(Payment.deleted_at.is_(None), Payment.status == 'pending').limit(1)
        )
    ).scalar_one_or_none()
    if not payment:
        pytest.skip('no pending payment')
    with pytest.raises((BusinessInvariantError, WorkflowRuleViolationError)):
        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.PAYMENT_REGISTER,
                InvariantContext(
                    payment_id=payment.id,
                    contract_id=payment.contract_id,
                    amount=Decimal('-10'),
                ),
            )
        )


@pytest.mark.asyncio
async def test_reject_receipt_without_payment(tenant_db):
    db = tenant_db
    with pytest.raises((BusinessInvariantError, WorkflowRuleViolationError)):
        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.RECEIPT_ISSUE,
                InvariantContext(payment_id=uuid4()),
            )
        )


@pytest.mark.asyncio
async def test_reject_invalid_sale_transition(tenant_db):
    db = tenant_db
    with pytest.raises((BusinessInvariantError, WorkflowRuleViolationError)):
        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.SALE_ADVANCE,
                InvariantContext(
                    from_state=SaleLotState.LEAD,
                    to_state=SaleLotState.COMPLETED,
                ),
            )
        )


@pytest.mark.asyncio
async def test_reject_approval_decide_missing(tenant_db):
    db = tenant_db
    with pytest.raises((BusinessInvariantError, WorkflowRuleViolationError)):
        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.APPROVAL_DECIDE,
                InvariantContext(approval_request_id=uuid4()),
            )
        )


@pytest.mark.asyncio
async def test_invariant_violation_writes_audit(tenant_db):
    db = tenant_db
    from sqlalchemy import text

    before = (
        await db.execute(
            text("SELECT count(*) FROM audit_logs WHERE action = 'invariant.violation'")
        )
    ).scalar_one()
    try:
        await InvariantEngine.assert_operation(
            db,
            InvariantOperation.SALE_START,
            InvariantContext(lot_id=uuid4()),
        )
    except BusinessInvariantError:
        pass
    else:
        pytest.fail('expected BusinessInvariantError')
    after = (
        await db.execute(
            text("SELECT count(*) FROM audit_logs WHERE action = 'invariant.violation'")
        )
    ).scalar_one()
    assert after >= before + 1


@pytest.mark.asyncio
async def test_mark_sold_without_contract_rejected(tenant_db):
    db = tenant_db
    lot = await _free_lot(db)
    with pytest.raises((BusinessInvariantError, WorkflowRuleViolationError)):
        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.LOT_MARK_SOLD,
                InvariantContext(lot_id=lot.id),
            )
        )


@pytest.mark.asyncio
async def test_sale_lot_policy_delegates_to_invariants(tenant_db):
    from app.modules.workflow.domain.sale_lot_policy import SaleLotPolicy

    db = tenant_db
    lot = (
        await db.execute(select(Lot).where(Lot.status == 'sold', Lot.deleted_at.is_(None)).limit(1))
    ).scalar_one_or_none()
    if not lot:
        pytest.skip('no sold lot')
    with pytest.raises((WorkflowRuleViolationError, WorkflowConflictError)):
        await SaleLotPolicy.assert_reservable(db, lot)


@pytest.mark.asyncio
async def test_qualified_to_reservation_allows_own_workflow_holding_lot(tenant_db):
    """Regression: SALE_ADVANCE to reservation must not 409 on the same workflow's lot."""
    db = tenant_db
    lot = await _free_lot(db)
    wf = WorkflowInstance(
        reference_number=f'WF-ADV-{uuid4().hex[:8]}',
        workflow_type='sale_lot',
        current_state=SaleLotState.QUALIFIED,
        subject_type='lead',
        subject_id=uuid4(),
        lot_id=lot.id,
        development_id=lot.development_id,
        version=1,
    )
    db.add(wf)
    await db.flush()

    # Must pass: this workflow already holds the lot.
    await run_or_workflow(
        InvariantEngine.assert_operation(
            db,
            InvariantOperation.SALE_ADVANCE,
            InvariantContext(
                workflow_id=wf.id,
                lot_id=lot.id,
                from_state=SaleLotState.QUALIFIED,
                to_state=SaleLotState.RESERVATION,
            ),
        )
    )

    # Still reject a *different* open workflow competing for the same lot.
    other = WorkflowInstance(
        reference_number=f'WF-ADV-{uuid4().hex[:8]}',
        workflow_type='sale_lot',
        current_state=SaleLotState.QUALIFIED,
        subject_type='lead',
        subject_id=uuid4(),
        lot_id=lot.id,
        development_id=lot.development_id,
        version=1,
    )
    db.add(other)
    await db.flush()
    with pytest.raises((BusinessInvariantError, WorkflowConflictError)):
        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.SALE_ADVANCE,
                InvariantContext(
                    workflow_id=other.id,
                    lot_id=lot.id,
                    from_state=SaleLotState.QUALIFIED,
                    to_state=SaleLotState.RESERVATION,
                ),
            )
        )

    wf.current_state = SaleLotState.CANCELLED
    other.current_state = SaleLotState.CANCELLED
