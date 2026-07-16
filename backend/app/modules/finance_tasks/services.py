"""Finance Task service — Sales → Cashier → workflow advance."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit_service import AuditService
from app.core.sequence import allocate_yearly_code
from app.models.finance_task import FinanceTask
from app.models.real_estate import Client, Contract, Lot, Receipt
from app.models.user import User
from app.models.workflow import WorkflowInstance
from app.modules.finance_tasks.schemas import (
    FinanceTaskConfirmRequest,
    FinanceTaskConfirmResult,
    FinanceTaskCreateHandoff,
    FinanceTaskResponse,
)
from app.modules.notifications.dispatcher import (
    NotificationChannel,
    NotificationDispatcher,
    NotificationMessage,
)
from app.modules.reservations.services.reservation_service import ReservationService
from app.modules.sales.services.contract_service import ContractService
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.workflow.domain.sale_lot_paths import (
    PAYMENT_PATH_FULL_CASH,
    PAYMENT_PATH_PARTIAL,
    is_full_cash_path,
    persist_payment_path,
)
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.domain.exceptions import (
    WorkflowConflictError,
    WorkflowNotFoundError,
    WorkflowRuleViolationError,
)
from app.modules.workflow.schemas.workflow import WorkflowAdvanceRequest
from app.modules.workflow.services.sale_workflow_engine import SaleWorkflowEngine

_RESPONSIBLE_DEPARTMENT = 'caixa'
_STATUS_PENDING = 'pending'
_STATUS_COMPLETED = 'completed'
_STATUS_CANCELLED = 'cancelled'


class FinanceTaskService:
    @staticmethod
    async def next_task_code(db: AsyncSession) -> str:
        return await allocate_yearly_code(
            db,
            table='finance_tasks',
            column='task_code',
            code_prefix='ENT',
            lock_namespace=6,
            width=6,
        )

    @staticmethod
    async def get_pending_for_workflow(
        db: AsyncSession, workflow_id: UUID
    ) -> FinanceTask | None:
        return (
            await db.execute(
                select(FinanceTask)
                .where(
                    FinanceTask.workflow_instance_id == workflow_id,
                    FinanceTask.status == _STATUS_PENDING,
                    FinanceTask.deleted_at.is_(None),
                )
                .order_by(FinanceTask.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

    @staticmethod
    async def get_by_id(db: AsyncSession, task_id: UUID) -> FinanceTask:
        task = await db.get(FinanceTask, task_id)
        if not task or task.deleted_at is not None:
            raise WorkflowNotFoundError('Tarefa financeira não encontrada')
        return task

    @staticmethod
    async def get_by_code(db: AsyncSession, task_code: str) -> FinanceTask:
        task = (
            await db.execute(
                select(FinanceTask).where(
                    FinanceTask.task_code == task_code.strip().upper(),
                    FinanceTask.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if not task:
            raise WorkflowNotFoundError('Tarefa financeira não encontrada')
        return task

    @staticmethod
    async def list_tasks(
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 50,
        status: str | None = _STATUS_PENDING,
        q: str | None = None,
    ) -> tuple[list[FinanceTask], int]:
        query = select(FinanceTask).where(FinanceTask.deleted_at.is_(None))
        if status:
            query = query.where(FinanceTask.status == status)
        if q:
            term = f'%{q.strip()}%'
            query = query.where(
                or_(
                    FinanceTask.task_code.ilike(term),
                    FinanceTask.notes.ilike(term),
                )
            )
        total = (
            await db.execute(select(func.count()).select_from(query.subquery()))
        ).scalar_one()
        rows = (
            await db.execute(
                query.order_by(FinanceTask.created_at.desc()).offset(skip).limit(limit)
            )
        ).scalars().all()
        return list(rows), int(total)

    @staticmethod
    async def to_response(db: AsyncSession, task: FinanceTask) -> FinanceTaskResponse:
        salesperson = await db.get(User, task.salesperson_id)
        client = await db.get(Client, task.client_id)
        lot = await db.get(Lot, task.lot_id)
        wf = await db.get(WorkflowInstance, task.workflow_instance_id)
        return FinanceTaskResponse(
            id=task.id,
            task_code=task.task_code,
            task_type=task.task_type,
            status=task.status,
            responsible_department=task.responsible_department,
            workflow_instance_id=task.workflow_instance_id,
            contract_id=task.contract_id,
            client_id=task.client_id,
            lot_id=task.lot_id,
            salesperson_id=task.salesperson_id,
            salesperson_name=salesperson.full_name if salesperson else None,
            client_name=client.full_name if client else None,
            lot_number=lot.lot_number if lot else None,
            workflow_reference=wf.reference_number if wf else None,
            expected_amount=task.expected_amount,
            payment_modality=task.payment_modality,
            notes=task.notes,
            payment_id=task.payment_id,
            receipt_id=task.receipt_id,
            completed_by_id=task.completed_by_id,
            completed_at=task.completed_at,
            created_at=task.created_at,
            updated_at=task.updated_at,
        )

    @staticmethod
    async def create_entrada_handoff(
        db: AsyncSession,
        *,
        workflow_id: UUID,
        payload: FinanceTaskCreateHandoff,
        user_id: UUID,
    ) -> FinanceTaskResponse:
        instance = await db.get(WorkflowInstance, workflow_id, with_for_update=True)
        if not instance or instance.deleted_at is not None:
            raise WorkflowNotFoundError('Negócio não encontrado')
        if instance.current_state != SaleLotState.RESERVATION:
            raise WorkflowRuleViolationError(
                'Handoff de entrada só é permitido no estado Reserva'
            )
        if payload.expected_state != instance.current_state:
            raise WorkflowConflictError(
                'O negócio foi actualizado noutra sessão. Actualize a página e tente novamente.'
            )
        if not instance.lot_id or not instance.client_id:
            raise WorkflowRuleViolationError('Cliente e lote são obrigatórios')

        existing = await FinanceTaskService.get_pending_for_workflow(db, workflow_id)
        if existing:
            return await FinanceTaskService.to_response(db, existing)

        await ReservationService.ensure_for_workflow(db, instance, seller_id=user_id)
        contract = await SaleFinanceHelper.get_contract_by_workflow(db, instance.id)
        if not contract:
            if not payload.contract:
                raise WorkflowRuleViolationError(
                    'Defina as condições do contrato para criar a tarefa financeira'
                )
            contract = await ContractService.create_for_workflow(
                db,
                instance,
                payload.contract,
                seller_id=user_id,
            )
        payment_path = (
            PAYMENT_PATH_FULL_CASH
            if contract.sale_modality == 'cash'
            else PAYMENT_PATH_PARTIAL
        )
        persist_payment_path(instance, payment_path)
        await db.flush()
        await FinanceTaskService._sync_entrada_due_date_for_cashier(db, contract)

        expected = FinanceTaskService._expected_amount(contract, payment_path)
        task_type = 'quitacao' if is_full_cash_path(payment_path) else 'entrada'
        task = FinanceTask(
            task_code=await FinanceTaskService.next_task_code(db),
            task_type=task_type,
            status=_STATUS_PENDING,
            responsible_department=_RESPONSIBLE_DEPARTMENT,
            workflow_instance_id=instance.id,
            contract_id=contract.id,
            client_id=instance.client_id,
            lot_id=instance.lot_id,
            salesperson_id=instance.owner_id or user_id,
            expected_amount=expected,
            payment_modality=contract.sale_modality,
            notes=payload.notes,
        )
        db.add(task)
        await db.flush()

        await AuditService.log(
            db,
            user_id=user_id,
            action='finance_task.create',
            entity_name='finance_task',
            entity_id=task.id,
            new_values={
                'task_code': task.task_code,
                'workflow_id': str(workflow_id),
                'expected_amount': str(expected),
                'payment_modality': contract.sale_modality,
                'status': task.status,
                'responsible_department': task.responsible_department,
            },
        )
        await FinanceTaskService._notify_cashiers_new_task(db, task)
        return await FinanceTaskService.to_response(db, task)

    @staticmethod
    async def cancel_pending_for_workflow(
        db: AsyncSession,
        workflow_id: UUID,
        *,
        user_id: UUID | None,
        reason: str | None = None,
    ) -> int:
        """Cancel open cashier tasks when the sale is cancelled."""
        tasks = (
            await db.execute(
                select(FinanceTask).where(
                    FinanceTask.workflow_instance_id == workflow_id,
                    FinanceTask.status == _STATUS_PENDING,
                    FinanceTask.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        for task in tasks:
            task.status = _STATUS_CANCELLED
            if reason:
                task.notes = ((task.notes or '') + f'\n[Cancelado] {reason}').strip()
            await AuditService.log(
                db,
                user_id=user_id,
                action='finance_task.cancel',
                entity_name='finance_task',
                entity_id=task.id,
                new_values={'task_code': task.task_code, 'status': task.status},
            )
        if tasks:
            await db.flush()
        return len(tasks)

    @staticmethod
    async def _sync_entrada_due_date_for_cashier(
        db: AsyncSession, contract: Contract
    ) -> None:
        """Entrada vence quando entra na fila do Caixa — sem multa por atraso de fila."""
        today = date.today()
        for payment in contract.payments or []:
            if payment.deleted_at is None and payment.installment_number is None:
                if payment.status in {'pending', 'partial', 'overdue'}:
                    payment.due_date = today
                    payment.penalty_amount = Decimal('0')
                    payment.accrued_interest = Decimal('0')
                    if payment.status == 'overdue' and Decimal(
                        str(payment.amount_paid or 0)
                    ) <= Decimal('0'):
                        payment.status = 'pending'
                break
        await db.flush()

    @staticmethod
    def _expected_amount(contract: Contract, payment_path: str) -> Decimal:
        if is_full_cash_path(payment_path):
            return Decimal(str(contract.total_amount))
        for payment in contract.payments or []:
            if payment.deleted_at is None and payment.installment_number is None:
                return Decimal(str(payment.amount_due or payment.original_amount or 0))
        return Decimal(str(contract.down_payment or 0))

    @staticmethod
    async def confirm(
        db: AsyncSession,
        *,
        task_id: UUID,
        payload: FinanceTaskConfirmRequest,
        user_id: UUID,
        user_permissions: set[str],
    ) -> FinanceTaskConfirmResult:
        task = (
            await db.execute(
                select(FinanceTask)
                .where(FinanceTask.id == task_id, FinanceTask.deleted_at.is_(None))
                .with_for_update()
            )
        ).scalar_one_or_none()
        if not task:
            raise WorkflowNotFoundError('Tarefa financeira não encontrada')
        if task.status != _STATUS_PENDING:
            raise WorkflowRuleViolationError(f'Tarefa financeira já está {task.status}')

        contract = await SaleFinanceHelper.get_contract_by_workflow(
            db, task.workflow_instance_id
        )
        if contract:
            await FinanceTaskService._sync_entrada_due_date_for_cashier(db, contract)

        advance = await SaleWorkflowEngine.advance(
            db,
            task.workflow_instance_id,
            WorkflowAdvanceRequest(
                expected_state=SaleLotState.RESERVATION,
                payment=payload.payment,
                observations=payload.notes or f'Confirmação Caixa {task.task_code}',
            ),
            user_id=user_id,
            user_permissions=user_permissions,
        )

        contract = await SaleFinanceHelper.get_contract_by_workflow(
            db, task.workflow_instance_id
        )
        paid = None
        receipt = None
        if contract:
            payments = [p for p in (contract.payments or []) if p.deleted_at is None and p.status == 'paid']
            if contract.sale_modality == 'cash':
                paid = payments[0] if payments else None
            else:
                paid = next((p for p in payments if p.installment_number is None), None) or (
                    payments[0] if payments else None
                )
            if paid:
                receipt = (
                    await db.execute(
                        select(Receipt)
                        .where(Receipt.payment_id == paid.id, Receipt.deleted_at.is_(None))
                        .order_by(Receipt.created_at.desc())
                        .limit(1)
                    )
                ).scalar_one_or_none()

        now = datetime.now(UTC)
        task.status = _STATUS_COMPLETED
        task.completed_at = now
        task.completed_by_id = user_id
        if payload.notes:
            task.notes = ((task.notes or '') + f'\n[Caixa] {payload.notes}').strip()
        if paid:
            task.payment_id = paid.id
        if receipt:
            task.receipt_id = receipt.id
        await db.flush()

        await AuditService.log(
            db,
            user_id=user_id,
            action='finance_task.confirm',
            entity_name='finance_task',
            entity_id=task.id,
            new_values={
                'task_code': task.task_code,
                'status': task.status,
                'payment_id': str(paid.id) if paid else None,
                'receipt_id': str(receipt.id) if receipt else None,
                'workflow_state': advance.workflow.current_state,
            },
        )
        await FinanceTaskService._notify_salesperson_completed(
            db, task, advance.workflow.current_state
        )

        return FinanceTaskConfirmResult(
            task=await FinanceTaskService.to_response(db, task),
            advance=advance,
        )

    @staticmethod
    async def _notify_cashiers_new_task(db: AsyncSession, task: FinanceTask) -> None:
        from app.core.permissions import PermissionCode, RoleCode
        from app.models.rbac import Role, RolePermission
        from app.models.real_estate import Permission

        role_codes = (RoleCode.CAIXA, RoleCode.FINANCEIRO, RoleCode.GERENTE)
        user_ids = (
            await db.execute(
                select(User.id)
                .join(Role, Role.id == User.role_id)
                .where(
                    Role.code.in_(role_codes),
                    User.deleted_at.is_(None),
                    User.is_active.is_(True),
                )
            )
        ).scalars().all()
        extra = (
            await db.execute(
                select(User.id)
                .join(Role, Role.id == User.role_id)
                .join(RolePermission, RolePermission.role_id == Role.id)
                .join(Permission, Permission.id == RolePermission.permission_id)
                .where(
                    Permission.code == PermissionCode.FINANCE_TASKS_CONFIRM,
                    RolePermission.deleted_at.is_(None),
                    User.deleted_at.is_(None),
                    User.is_active.is_(True),
                )
            )
        ).scalars().all()
        recipients = set(user_ids) | set(extra)
        body = (
            f'Tarefa {task.task_code} pendente — valor esperado '
            f'{task.expected_amount} ({task.payment_modality}).'
        )
        for uid in recipients:
            await NotificationDispatcher.send(
                db,
                NotificationMessage(
                    title='Nova tarefa financeira (Caixa)',
                    body=body,
                    channel=NotificationChannel.IN_APP,
                    recipient_user_id=uid,
                    entity_type='finance_task',
                    entity_id=task.id,
                    metadata={'task_code': task.task_code},
                ),
            )

    @staticmethod
    async def _notify_salesperson_completed(
        db: AsyncSession, task: FinanceTask, new_state: str
    ) -> None:
        await NotificationDispatcher.send(
            db,
            NotificationMessage(
                title='Entrada confirmada pelo Caixa',
                body=(
                    f'Tarefa {task.task_code} concluída. '
                    f'O negócio avançou para «{new_state}».'
                ),
                channel=NotificationChannel.IN_APP,
                recipient_user_id=task.salesperson_id,
                entity_type='workflow_instance',
                entity_id=task.workflow_instance_id,
                metadata={
                    'task_code': task.task_code,
                    'finance_task_id': str(task.id),
                },
            ),
        )
