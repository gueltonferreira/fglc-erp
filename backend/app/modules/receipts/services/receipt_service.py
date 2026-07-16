from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit_service import AuditService
from app.models.real_estate import Client, Contract, Payment, Receipt
from app.modules.receipts.schemas.receipt import ReceiptDetailResponse, ReceiptListItem
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError


class ReceiptService:
    @staticmethod
    def _active(query):
        return query.where(Receipt.deleted_at.is_(None))

    @staticmethod
    async def list(
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 50,
        search: str | None = None,
        seller_id: UUID | None = None,
    ) -> tuple[list[ReceiptListItem], int]:
        query = (
            select(Receipt)
            .join(Payment, Payment.id == Receipt.payment_id)
            .join(Contract, Contract.id == Payment.contract_id)
            .join(Client, Client.id == Contract.client_id)
            .order_by(Receipt.issued_at.desc())
        )
        query = ReceiptService._active(query)
        if seller_id:
            query = query.where(Contract.seller_id == seller_id)
        if search:
            term = f'%{search.strip()}%'
            query = query.where(
                Receipt.receipt_number.ilike(term)
                | Contract.contract_number.ilike(term)
                | Client.full_name.ilike(term)
            )
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar_one()
        result = await db.execute(query.offset(skip).limit(limit))
        items: list[ReceiptListItem] = []
        for receipt in result.scalars().all():
            payment = await db.get(Payment, receipt.payment_id)
            contract_number = None
            client_name = None
            installment_number = None
            if payment:
                contract = await db.get(Contract, payment.contract_id)
                if contract:
                    contract_number = contract.contract_number
                    client = await db.get(Client, contract.client_id)
                    client_name = client.full_name if client else None
                installment_number = payment.installment_number
            items.append(
                ReceiptListItem(
                    id=receipt.id,
                    receipt_number=receipt.receipt_number,
                    payment_id=receipt.payment_id,
                    issued_by_id=receipt.issued_by_id,
                    issued_at=receipt.issued_at,
                    amount=receipt.amount,
                    status=receipt.status,
                    contract_number=contract_number,
                    client_name=client_name,
                    installment_number=installment_number,
                )
            )
        return items, total

    @staticmethod
    async def get_by_id(db: AsyncSession, receipt_id: UUID) -> ReceiptDetailResponse | None:
        query = ReceiptService._active(
            select(Receipt)
            .options(selectinload(Receipt.payment).selectinload(Payment.contract))
            .where(Receipt.id == receipt_id)
        )
        result = await db.execute(query)
        receipt = result.scalar_one_or_none()
        if not receipt:
            return None
        payment = receipt.payment
        contract = payment.contract if payment else None
        client_name = None
        if contract:
            client = await db.get(Client, contract.client_id)
            client_name = client.full_name if client else None
        issued_by_name = None
        if receipt.issued_by_id:
            from app.models.user import User

            user = await db.get(User, receipt.issued_by_id)
            issued_by_name = user.full_name if user else None
        return ReceiptDetailResponse(
            id=receipt.id,
            receipt_number=receipt.receipt_number,
            payment_id=receipt.payment_id,
            issued_by_id=receipt.issued_by_id,
            issued_at=receipt.issued_at,
            amount=receipt.amount,
            status=receipt.status,
            contract_number=contract.contract_number if contract else None,
            client_name=client_name,
            installment_number=payment.installment_number if payment else None,
            payment_method=payment.payment_method if payment else None,
            notes=receipt.notes,
            issued_by_name=issued_by_name,
        )

    @staticmethod
    async def cancel(
        db: AsyncSession,
        receipt_id: UUID,
        reason: str,
        *,
        user_id: UUID | None,
    ) -> Receipt:
        from app.platform.invariants.compat import run_or_workflow
        from app.platform.invariants.context import InvariantContext
        from app.platform.invariants.engine import InvariantEngine
        from app.platform.invariants.operations import InvariantOperation

        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.RECEIPT_CANCEL,
                InvariantContext(receipt_id=receipt_id, user_id=user_id),
            )
        )

        receipt = (
            await db.execute(
                select(Receipt)
                .where(Receipt.id == receipt_id, Receipt.deleted_at.is_(None))
                .with_for_update()
            )
        ).scalar_one_or_none()
        if not receipt:
            raise WorkflowRuleViolationError('Recibo não encontrado')
        if receipt.status == 'cancelled':
            raise WorkflowRuleViolationError('Recibo já está cancelado')
        receipt.status = 'cancelled'
        receipt.notes = reason
        await db.flush()
        await AuditService.log(
            db,
            user_id=user_id,
            action='receipt.cancel',
            entity_name='receipt',
            entity_id=receipt.id,
            new_values={'reason': reason},
        )
        return receipt
