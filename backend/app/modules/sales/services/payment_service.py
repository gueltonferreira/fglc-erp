from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Payment
from app.models.workflow import WorkflowInstance
from app.modules.finance.services.financial_engine import FinancialEngine
from app.modules.finance.services.receivable_service import ReceivableService
from app.modules.sales.schemas.sale import PaymentRegister
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError


class PaymentService:
    ALLOWED_WORKFLOW_STATES = frozenset({
        SaleLotState.RESERVATION,
        SaleLotState.ENTRADA_RECEBIDA,
        SaleLotState.CONTRACT_SIGNED,
        SaleLotState.PAYMENT_PLAN,
        SaleLotState.IN_PAYMENT,
    })

    @staticmethod
    async def _assert_workflow_allows_payment(db: AsyncSession, contract) -> None:
        if not contract.workflow_instance_id:
            raise WorkflowRuleViolationError(
                'Pagamentos só podem ser registados via fluxo de venda associado'
            )
        workflow = await db.get(WorkflowInstance, contract.workflow_instance_id)
        if not workflow or workflow.deleted_at is not None:
            raise WorkflowRuleViolationError('Negócio associado não encontrado')
        if workflow.current_state not in PaymentService.ALLOWED_WORKFLOW_STATES:
            raise WorkflowRuleViolationError(
                'Pagamentos só podem ser registados nas fases financeiras do negócio'
            )

    @staticmethod
    async def register_payment(
        db: AsyncSession,
        contract_id: UUID,
        payment_id: UUID,
        data: PaymentRegister,
        *,
        user_id: UUID | None,
        skip_workflow_check: bool = False,
    ) -> tuple[Payment, object]:
        from decimal import Decimal as _D

        from app.platform.invariants.compat import run_or_workflow
        from app.platform.invariants.context import InvariantContext
        from app.platform.invariants.engine import InvariantEngine
        from app.platform.invariants.operations import InvariantOperation

        contract = await SaleFinanceHelper.get_contract_with_payments(db, contract_id)
        if not contract:
            raise WorkflowRuleViolationError('Contrato não encontrado')
        if contract.status == 'cancelled':
            raise WorkflowRuleViolationError('Contrato cancelado')

        if not skip_workflow_check:
            await PaymentService._assert_workflow_allows_payment(db, contract)

        payment = (
            await db.execute(
                select(Payment)
                .where(
                    Payment.id == payment_id,
                    Payment.contract_id == contract_id,
                    Payment.deleted_at.is_(None),
                )
                .with_for_update()
            )
        ).scalar_one_or_none()
        if not payment:
            raise WorkflowRuleViolationError('Prestação não encontrada')

        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.PAYMENT_REGISTER,
                InvariantContext(
                    payment_id=payment.id,
                    contract_id=contract.id,
                    client_id=contract.client_id,
                    amount=_D(str(data.amount_paid)),
                    user_id=user_id,
                    extras={'allow_overpayment': bool(getattr(data, 'allow_overpayment', False))},
                ),
            )
        )

        return await FinancialEngine.register_payment(
            db, contract, payment, data, user_id=user_id
        )

    @staticmethod
    async def is_contract_settled(db: AsyncSession, contract_id: UUID) -> bool:
        from app.modules.finance.services.calculator import FinanceCalculator

        contract = await SaleFinanceHelper.get_contract_with_payments(db, contract_id)
        if not contract:
            return False
        if await ReceivableService.has_open_obligations(db, contract_id):
            return False
        return FinanceCalculator.is_fully_paid(contract)
