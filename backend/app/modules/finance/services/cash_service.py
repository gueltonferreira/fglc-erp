from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit_service import AuditService
from app.models.finance import CashSession
from app.modules.finance.constants import CASH_PAYMENT_METHOD
from app.modules.sales.schemas.finance_inputs import CashSessionCloseRequest, CashSessionOpenRequest
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError


class CashService:
    @staticmethod
    async def get_open_session(db: AsyncSession) -> CashSession | None:
        result = await db.execute(
            select(CashSession).where(
                CashSession.status == 'open',
                CashSession.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def open_session(
        db: AsyncSession,
        data: CashSessionOpenRequest,
        *,
        user_id: UUID,
    ) -> CashSession:
        existing = await CashService.get_open_session(db)
        if existing:
            raise WorkflowRuleViolationError('Já existe uma sessão de caixa aberta')
        now = datetime.now(UTC)
        session = CashSession(
            opened_by_id=user_id,
            opened_at=now,
            status='open',
            opening_balance=Decimal(str(data.opening_balance)),
            notes=data.notes,
        )
        db.add(session)
        await db.flush()
        await AuditService.log(
            db,
            user_id=user_id,
            action='cash.open',
            entity_name='cash_session',
            entity_id=session.id,
            new_values={'opening_balance': str(data.opening_balance)},
        )
        return session

    @staticmethod
    async def close_session(
        db: AsyncSession,
        session_id: UUID,
        data: CashSessionCloseRequest,
        *,
        user_id: UUID,
    ) -> CashSession:
        session = (
            await db.execute(
                select(CashSession)
                .where(CashSession.id == session_id, CashSession.deleted_at.is_(None))
                .with_for_update()
            )
        ).scalar_one_or_none()
        if not session:
            raise WorkflowRuleViolationError('Sessão de caixa não encontrada')
        if session.status != 'open':
            raise WorkflowRuleViolationError('Sessão de caixa já está fechada')

        from app.models.real_estate import Payment, Receipt

        cash_total = (
            await db.execute(
                select(Receipt.amount)
                .join(Payment, Payment.id == Receipt.payment_id)
                .where(
                    Receipt.deleted_at.is_(None),
                    Receipt.status == 'issued',
                    Receipt.issued_at >= session.opened_at,
                    Payment.payment_method == CASH_PAYMENT_METHOD,
                )
            )
        ).scalars().all()
        expected = session.opening_balance + sum(
            (Decimal(str(amount)) for amount in cash_total), Decimal('0')
        )

        now = datetime.now(UTC)
        session.status = 'closed'
        session.closed_by_id = user_id
        session.closed_at = now
        session.closing_balance = Decimal(str(data.closing_balance))
        session.expected_cash = expected
        if data.notes:
            session.notes = data.notes
        await db.flush()
        await AuditService.log(
            db,
            user_id=user_id,
            action='cash.close',
            entity_name='cash_session',
            entity_id=session.id,
            new_values={
                'closing_balance': str(data.closing_balance),
                'expected_cash': str(expected),
            },
        )
        return session
