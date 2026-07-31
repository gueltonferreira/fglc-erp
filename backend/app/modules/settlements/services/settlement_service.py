from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit_service import AuditService
from app.core.config import settings
from app.models.development_obligation import (
    DevelopmentFinancialObligation,
    DevelopmentObligationLotEvent,
)
from app.models.real_estate import Client, Contract, Development, Lot, Payment, User
from app.models.settlement import (
    SettlementObligation,
    SettlementPayment,
    SettlementPaymentAttachment,
)
from app.models.workflow import WorkflowInstance
from app.modules.development_obligations.constants import CALCULATION_RULE_FIXED_PER_SOLD_LOT
from app.modules.settlements.constants import (
    ALLOWED_ATTACHMENT_EXTENSIONS,
    ALLOWED_ATTACHMENT_MIME,
    DEFAULT_DUE_DAYS,
    MAX_ATTACHMENT_BYTES,
    PAYMENT_METHODS,
    SETTLEMENT_STATUS_OVERDUE,
    SETTLEMENT_STATUS_PAID,
    SETTLEMENT_STATUS_PARTIAL,
    SETTLEMENT_STATUS_PENDING,
    SETTLEMENT_STATUSES,
)
from app.modules.settlements.schemas.settlement import (
    DevelopmentSettlementSummary,
    SettlementAlert,
    SettlementAttachmentResponse,
    SettlementPaymentCreate,
    SettlementPaymentResponse,
    SettlementReconciliation,
    SettlementResponse,
)
from app.modules.workflow.domain.exceptions import WorkflowNotFoundError, WorkflowRuleViolationError


class SettlementService:
    @staticmethod
    def _lot_code(lot: Lot) -> str:
        if lot.registry_number:
            return lot.registry_number
        if lot.block:
            return f'{lot.block}-{lot.lot_number}'
        return lot.lot_number

    @staticmethod
    async def _amount_per_lot_for_development(
        db: AsyncSession,
        development_id: UUID,
    ) -> tuple[Decimal, UUID | None]:
        result = await db.execute(
            select(DevelopmentFinancialObligation).where(
                DevelopmentFinancialObligation.development_id == development_id,
                DevelopmentFinancialObligation.deleted_at.is_(None),
                DevelopmentFinancialObligation.status == 'active',
                DevelopmentFinancialObligation.calculation_rule_type
                == CALCULATION_RULE_FIXED_PER_SOLD_LOT,
            )
        )
        obligation = result.scalars().first()
        if not obligation:
            return Decimal('0'), None
        raw = (obligation.rule_config or {}).get('amount_per_lot', '0')
        return Decimal(str(raw)), obligation.id

    @staticmethod
    async def _total_paid(db: AsyncSession, settlement_id: UUID) -> Decimal:
        result = await db.execute(
            select(func.coalesce(func.sum(SettlementPayment.amount), 0)).where(
                SettlementPayment.settlement_id == settlement_id,
                SettlementPayment.deleted_at.is_(None),
            )
        )
        return Decimal(str(result.scalar_one()))

    @staticmethod
    def _compute_status(
        *,
        amount_due: Decimal,
        amount_paid: Decimal,
        due_date: date | None,
        current_status: str,
    ) -> tuple[str, bool]:
        if current_status == 'waived':
            return 'waived', False
        remaining = max(amount_due - amount_paid, Decimal('0'))
        if amount_due <= 0 or remaining <= 0:
            return SETTLEMENT_STATUS_PAID, False
        if amount_paid > 0:
            base = SETTLEMENT_STATUS_PARTIAL
        else:
            base = SETTLEMENT_STATUS_PENDING
        is_overdue = bool(
            due_date and due_date < date.today() and remaining > 0
        )
        if is_overdue:
            return SETTLEMENT_STATUS_OVERDUE, True
        return base, False

    @staticmethod
    async def _refresh_status(db: AsyncSession, settlement: SettlementObligation) -> None:
        paid = await SettlementService._total_paid(db, settlement.id)
        status, _ = SettlementService._compute_status(
            amount_due=settlement.amount_due,
            amount_paid=paid,
            due_date=settlement.due_date,
            current_status=settlement.status,
        )
        settlement.status = status
        await db.flush()

    @staticmethod
    async def _user_name(db: AsyncSession, user_id: UUID | None) -> str | None:
        if not user_id:
            return None
        user = await db.get(User, user_id)
        return user.full_name if user else None

    @staticmethod
    async def _to_response(
        db: AsyncSession,
        settlement: SettlementObligation,
    ) -> SettlementResponse:
        amount_paid = await SettlementService._total_paid(db, settlement.id)
        remaining = max(settlement.amount_due - amount_paid, Decimal('0'))
        status, is_overdue = SettlementService._compute_status(
            amount_due=settlement.amount_due,
            amount_paid=amount_paid,
            due_date=settlement.due_date,
            current_status=settlement.status,
        )
        return SettlementResponse(
            id=settlement.id,
            development_id=settlement.development_id,
            development_name=settlement.development_name or '—',
            lot_id=settlement.lot_id,
            lot_code=settlement.lot_code,
            client_id=settlement.client_id,
            client_name=settlement.client_name,
            contract_id=settlement.contract_id,
            contract_number=settlement.contract_number,
            workflow_instance_id=settlement.workflow_instance_id,
            workflow_reference=settlement.workflow_reference,
            commercial_agent_id=settlement.commercial_agent_id,
            commercial_agent_name=settlement.commercial_agent_name,
            sale_value=settlement.sale_value,
            amount_due=settlement.amount_due,
            amount_paid=amount_paid,
            remaining_balance=remaining,
            due_date=settlement.due_date,
            status=status,
            status_label=SETTLEMENT_STATUSES.get(status, status),
            is_overdue=is_overdue,
            created_at=settlement.created_at,
            updated_at=settlement.updated_at,
        )

    @staticmethod
    async def _get_settlement(db: AsyncSession, settlement_id: UUID) -> SettlementObligation:
        result = await db.execute(
            select(SettlementObligation).where(
                SettlementObligation.id == settlement_id,
                SettlementObligation.deleted_at.is_(None),
            )
        )
        settlement = result.scalar_one_or_none()
        if not settlement:
            raise WorkflowNotFoundError('Obrigação de liquidação não encontrada')
        return settlement

    @staticmethod
    async def get_by_workflow(
        db: AsyncSession,
        workflow_id: UUID,
    ) -> SettlementResponse | None:
        result = await db.execute(
            select(SettlementObligation).where(
                SettlementObligation.workflow_instance_id == workflow_id,
                SettlementObligation.deleted_at.is_(None),
            )
        )
        settlement = result.scalar_one_or_none()
        if not settlement:
            return None
        return await SettlementService._to_response(db, settlement)

    @staticmethod
    async def _find_settlement_for_workflow(
        db: AsyncSession,
        instance: WorkflowInstance,
    ) -> SettlementObligation | None:
        result = await db.execute(
            select(SettlementObligation).where(
                SettlementObligation.workflow_instance_id == instance.id,
                SettlementObligation.deleted_at.is_(None),
            )
        )
        settlement = result.scalar_one_or_none()
        if settlement:
            return settlement
        if not instance.lot_id:
            return None
        lot_result = await db.execute(
            select(SettlementObligation).where(
                SettlementObligation.lot_id == instance.lot_id,
                SettlementObligation.deleted_at.is_(None),
            )
        )
        return lot_result.scalar_one_or_none()

    @staticmethod
    async def _development_id_for_workflow(
        db: AsyncSession,
        instance: WorkflowInstance,
    ) -> UUID | None:
        if instance.development_id:
            return instance.development_id
        if not instance.lot_id:
            return None
        lot = await db.get(Lot, instance.lot_id)
        return lot.development_id if lot and lot.deleted_at is None else None

    @staticmethod
    def _format_closure_blocker_message(
        *,
        development_name: str,
        amount_due: Decimal | None = None,
        amount_paid: Decimal | None = None,
        remaining: Decimal | None = None,
        missing_settlement: bool = False,
    ) -> str:
        if missing_settlement:
            return (
                'Encerramento administrativo bloqueado. '
                f'Não existe obrigação de liquidação registada para {development_name}. '
                'Regularize a liquidação ao empreendimento antes de concluir administrativamente.'
            )
        return (
            'Encerramento administrativo bloqueado.\n'
            f'Liquidação em aberto para {development_name}:\n'
            f'Devido: {amount_due} MT\n'
            f'Pago: {amount_paid} MT\n'
            f'Em dívida: {remaining} MT'
        )

    @staticmethod
    async def get_closure_blocker_for_workflow(
        db: AsyncSession,
        workflow_id: UUID,
    ) -> str | None:
        instance = await db.get(WorkflowInstance, workflow_id)
        if not instance or instance.deleted_at is not None:
            return None

        development_id = await SettlementService._development_id_for_workflow(db, instance)
        if not development_id:
            return None

        amount_per_lot, _ = await SettlementService._amount_per_lot_for_development(
            db, development_id
        )
        if amount_per_lot <= 0:
            return None

        dev = await db.get(Development, development_id)
        development_name = dev.name if dev else 'Empreendimento'

        settlement = await SettlementService._find_settlement_for_workflow(db, instance)
        if not settlement and instance.lot_id:
            lot = await db.get(Lot, instance.lot_id)
            if lot and lot.deleted_at is None and lot.status == 'sold':
                await SettlementService.sync_for_lot(db, instance.lot_id)
                settlement = await SettlementService._find_settlement_for_workflow(db, instance)

        if not settlement:
            return SettlementService._format_closure_blocker_message(
                development_name=development_name,
                missing_settlement=True,
            )

        if settlement.status == 'waived':
            return None

        amount_paid = await SettlementService._total_paid(db, settlement.id)
        remaining = max(settlement.amount_due - amount_paid, Decimal('0'))
        if remaining <= 0:
            return None

        name = settlement.development_name or development_name
        return SettlementService._format_closure_blocker_message(
            development_name=name,
            amount_due=settlement.amount_due,
            amount_paid=amount_paid,
            remaining=remaining,
        )

    @staticmethod
    async def has_outstanding_for_workflow(db: AsyncSession, workflow_id: UUID) -> bool:
        blocker = await SettlementService.get_closure_blocker_for_workflow(db, workflow_id)
        return blocker is not None

    @staticmethod
    async def list_settlements(
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 50,
        development_id: UUID | None = None,
        status: str | None = None,
        overdue_only: bool = False,
        search: str | None = None,
    ) -> tuple[list[SettlementResponse], int]:
        filters = [SettlementObligation.deleted_at.is_(None)]
        if development_id:
            filters.append(SettlementObligation.development_id == development_id)
        if status:
            filters.append(SettlementObligation.status == status)
        if overdue_only:
            filters.append(SettlementObligation.status == SETTLEMENT_STATUS_OVERDUE)
        if search:
            term = f'%{search.strip()}%'
            filters.append(
                or_(
                    SettlementObligation.lot_code.ilike(term),
                    SettlementObligation.client_name.ilike(term),
                    SettlementObligation.contract_number.ilike(term),
                    SettlementObligation.workflow_reference.ilike(term),
                )
            )

        total = (
            await db.execute(
                select(func.count()).select_from(SettlementObligation).where(*filters)
            )
        ).scalar_one()

        rows = (
            await db.execute(
                select(SettlementObligation)
                .where(*filters)
                .order_by(SettlementObligation.created_at.desc())
                .offset(skip)
                .limit(limit)
            )
        ).scalars().all()

        items = [await SettlementService._to_response(db, row) for row in rows]
        return items, int(total)

    @staticmethod
    async def get_settlement(db: AsyncSession, settlement_id: UUID) -> SettlementResponse:
        settlement = await SettlementService._get_settlement(db, settlement_id)
        return await SettlementService._to_response(db, settlement)

    @staticmethod
    async def create_for_sold_lot(
        db: AsyncSession,
        *,
        lot_id: UUID,
        user_id: UUID | None = None,
    ) -> SettlementResponse | None:
        lot = await db.get(Lot, lot_id)
        if not lot or lot.deleted_at is not None or lot.status != 'sold':
            return None

        existing = await db.execute(
            select(SettlementObligation).where(
                SettlementObligation.lot_id == lot_id,
                SettlementObligation.deleted_at.is_(None),
            )
        )
        if existing.scalar_one_or_none():
            return None

        wf_result = await db.execute(
            select(WorkflowInstance)
            .where(
                WorkflowInstance.lot_id == lot_id,
                WorkflowInstance.deleted_at.is_(None),
                WorkflowInstance.workflow_type.in_(('sale_lot', 'sale')),
            )
            .order_by(WorkflowInstance.created_at.desc())
        )
        workflow = wf_result.scalars().first()
        if not workflow:
            return None

        contract: Contract | None = None
        if workflow.contract_id:
            contract = await db.get(Contract, workflow.contract_id)
        if not contract:
            c_result = await db.execute(
                select(Contract).where(
                    Contract.workflow_instance_id == workflow.id,
                    Contract.deleted_at.is_(None),
                )
            )
            contract = c_result.scalar_one_or_none()

        client: Client | None = None
        if workflow.client_id:
            client = await db.get(Client, workflow.client_id)
        elif contract and contract.client_id:
            client = await db.get(Client, contract.client_id)

        dev = await db.get(Development, lot.development_id)
        amount_due, source_id = await SettlementService._amount_per_lot_for_development(
            db, lot.development_id
        )
        if amount_due <= 0:
            return None

        sale_value = contract.total_amount if contract else lot.price
        agent_id = contract.seller_id if contract else workflow.owner_id
        agent_name = await SettlementService._user_name(db, agent_id)

        settlement = SettlementObligation(
            development_id=lot.development_id,
            lot_id=lot.id,
            client_id=client.id if client else workflow.client_id,
            contract_id=contract.id if contract else None,
            workflow_instance_id=workflow.id,
            commercial_agent_id=agent_id,
            source_obligation_id=source_id,
            lot_code=SettlementService._lot_code(lot),
            contract_number=contract.contract_number if contract else None,
            client_name=client.full_name if client else None,
            commercial_agent_name=agent_name,
            development_name=dev.name if dev else None,
            workflow_reference=workflow.reference_number,
            sale_value=sale_value,
            amount_due=amount_due,
            due_date=date.today() + timedelta(days=DEFAULT_DUE_DAYS),
            status=SETTLEMENT_STATUS_PENDING,
        )
        db.add(settlement)
        await db.flush()

        await AuditService.log(
            db,
            user_id=user_id,
            action='settlement.create',
            entity_name='settlement_obligation',
            entity_id=settlement.id,
            new_values={
                'lot_id': str(lot.id),
                'lot_code': settlement.lot_code,
                'amount_due': str(amount_due),
                'workflow_instance_id': str(workflow.id),
            },
        )
        return await SettlementService._to_response(db, settlement)

    @staticmethod
    async def sync_for_lot(
        db: AsyncSession,
        lot_id: UUID,
        *,
        user_id: UUID | None = None,
    ) -> SettlementResponse | None:
        return await SettlementService.create_for_sold_lot(
            db, lot_id=lot_id, user_id=user_id
        )

    @staticmethod
    async def ensure_settlement_for_sold_lot(
        db: AsyncSession,
        *,
        lot_id: UUID,
        user_id: UUID | None = None,
    ) -> SettlementResponse | None:
        lot = await db.get(Lot, lot_id)
        if not lot or lot.deleted_at is not None:
            raise WorkflowRuleViolationError(
                'Não foi possível criar a liquidação — lote não encontrado.'
            )
        if lot.status != 'sold':
            raise WorkflowRuleViolationError(
                'Não foi possível criar a liquidação — o lote ainda não está vendido.'
            )

        amount_per_lot, _ = await SettlementService._amount_per_lot_for_development(
            db, lot.development_id
        )
        if amount_per_lot <= 0:
            return None

        existing = (
            await db.execute(
                select(SettlementObligation).where(
                    SettlementObligation.lot_id == lot_id,
                    SettlementObligation.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if existing:
            return await SettlementService._to_response(db, existing)

        created = await SettlementService.create_for_sold_lot(
            db, lot_id=lot_id, user_id=user_id
        )
        if not created:
            dev = await db.get(Development, lot.development_id)
            development_name = dev.name if dev else 'Empreendimento'
            raise WorkflowRuleViolationError(
                'Falha ao criar a obrigação de liquidação para '
                f'{development_name}. Regularize a configuração financeira do empreendimento.'
            )
        return created

    @staticmethod
    async def _payment_to_response(
        db: AsyncSession,
        payment: SettlementPayment,
    ) -> SettlementPaymentResponse:
        return SettlementPaymentResponse(
            id=payment.id,
            payment_date=payment.payment_date,
            amount=payment.amount,
            payment_method=payment.payment_method,
            payment_method_label=PAYMENT_METHODS.get(
                payment.payment_method, payment.payment_method
            ),
            bank=payment.bank,
            reference=payment.reference,
            notes=payment.notes,
            registered_by_id=payment.registered_by_id,
            registered_by_name=await SettlementService._user_name(
                db, payment.registered_by_id
            ),
            created_at=payment.created_at,
            attachments=[
                SettlementAttachmentResponse(
                    id=a.id,
                    file_name=a.file_name,
                    mime_type=a.mime_type,
                    file_size=a.file_size,
                    uploaded_by_id=a.uploaded_by_id,
                    created_at=a.created_at,
                )
                for a in payment.attachments
                if a.deleted_at is None
            ],
        )

    @staticmethod
    async def list_payments(
        db: AsyncSession,
        settlement_id: UUID,
    ) -> list[SettlementPaymentResponse]:
        await SettlementService._get_settlement(db, settlement_id)
        result = await db.execute(
            select(SettlementPayment)
            .options(selectinload(SettlementPayment.attachments))
            .where(
                SettlementPayment.settlement_id == settlement_id,
                SettlementPayment.deleted_at.is_(None),
            )
            .order_by(
                SettlementPayment.payment_date.desc(),
                SettlementPayment.created_at.desc(),
            )
        )
        payments = result.scalars().all()
        return [
            await SettlementService._payment_to_response(db, payment)
            for payment in payments
        ]

    @staticmethod
    async def register_payment(
        db: AsyncSession,
        settlement_id: UUID,
        payload: SettlementPaymentCreate,
        *,
        user_id: UUID | None,
    ) -> SettlementPaymentResponse:
        settlement = await SettlementService._get_settlement(db, settlement_id)
        if settlement.status == 'waived':
            raise WorkflowRuleViolationError(
                'Obrigação dispensada — não é possível registar pagamentos'
            )

        amount_paid = await SettlementService._total_paid(db, settlement.id)
        remaining = max(settlement.amount_due - amount_paid, Decimal('0'))
        if remaining <= 0 and settlement.amount_due > 0:
            raise WorkflowRuleViolationError('Obrigação já está integralmente paga')
        if payload.amount > remaining:
            raise WorkflowRuleViolationError(
                f'Valor excede o saldo em dívida ({remaining})'
            )

        payment = SettlementPayment(
            settlement_id=settlement.id,
            payment_date=payload.payment_date,
            amount=payload.amount,
            payment_method=payload.payment_method,
            bank=payload.bank,
            reference=payload.reference,
            notes=payload.notes,
            registered_by_id=user_id,
        )
        db.add(payment)
        await db.flush()
        await SettlementService._refresh_status(db, settlement)

        await AuditService.log(
            db,
            user_id=user_id,
            action='settlement.payment',
            entity_name='settlement_payment',
            entity_id=payment.id,
            new_values={
                'settlement_id': str(settlement.id),
                'amount': str(payment.amount),
                'payment_date': payment.payment_date.isoformat(),
            },
        )
        return SettlementPaymentResponse(
            id=payment.id,
            payment_date=payment.payment_date,
            amount=payment.amount,
            payment_method=payment.payment_method,
            payment_method_label=PAYMENT_METHODS.get(
                payment.payment_method, payment.payment_method
            ),
            bank=payment.bank,
            reference=payment.reference,
            notes=payment.notes,
            registered_by_id=payment.registered_by_id,
            registered_by_name=await SettlementService._user_name(
                db, payment.registered_by_id
            ),
            created_at=payment.created_at,
            attachments=[],
        )

    @staticmethod
    def _validate_attachment(file_name: str, mime_type: str | None, content: bytes) -> None:
        if len(content) > MAX_ATTACHMENT_BYTES:
            raise WorkflowRuleViolationError(
                'Ficheiro excede o tamanho máximo permitido (10 MB)'
            )
        ext = Path(file_name).suffix.lower()
        if ext not in ALLOWED_ATTACHMENT_EXTENSIONS:
            raise WorkflowRuleViolationError('Extensão de ficheiro não permitida')
        if mime_type and mime_type not in ALLOWED_ATTACHMENT_MIME:
            raise WorkflowRuleViolationError('Tipo de ficheiro não permitido')

    @staticmethod
    def _store_attachment(file_name: str, content: bytes) -> str:
        ext = Path(file_name).suffix.lower()
        stored_name = f'{uuid4()}{ext}'
        relative_path = f'settlements/{stored_name}'
        full_path = Path(settings.upload_dir) / relative_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_bytes(content)
        return relative_path

    @staticmethod
    async def add_payment_attachment(
        db: AsyncSession,
        payment_id: UUID,
        *,
        file_name: str,
        file_content: bytes,
        mime_type: str | None,
        user_id: UUID | None,
    ) -> SettlementAttachmentResponse:
        result = await db.execute(
            select(SettlementPayment).where(
                SettlementPayment.id == payment_id,
                SettlementPayment.deleted_at.is_(None),
            )
        )
        payment = result.scalar_one_or_none()
        if not payment:
            raise WorkflowNotFoundError('Pagamento não encontrado')

        SettlementService._validate_attachment(file_name, mime_type, file_content)
        relative_path = SettlementService._store_attachment(file_name, file_content)
        attachment = SettlementPaymentAttachment(
            payment_id=payment.id,
            file_name=file_name,
            file_path=relative_path,
            mime_type=mime_type,
            file_size=len(file_content),
            uploaded_by_id=user_id,
        )
        db.add(attachment)
        await db.flush()

        await AuditService.log(
            db,
            user_id=user_id,
            action='settlement.attachment_upload',
            entity_name='settlement_payment_attachment',
            entity_id=attachment.id,
            new_values={
                'payment_id': str(payment.id),
                'file_name': file_name,
            },
        )
        return SettlementAttachmentResponse(
            id=attachment.id,
            file_name=attachment.file_name,
            mime_type=attachment.mime_type,
            file_size=attachment.file_size,
            uploaded_by_id=attachment.uploaded_by_id,
            created_at=attachment.created_at,
        )

    @staticmethod
    async def get_attachment(
        db: AsyncSession,
        attachment_id: UUID,
    ) -> SettlementPaymentAttachment:
        result = await db.execute(
            select(SettlementPaymentAttachment).where(
                SettlementPaymentAttachment.id == attachment_id,
                SettlementPaymentAttachment.deleted_at.is_(None),
            )
        )
        attachment = result.scalar_one_or_none()
        if not attachment:
            raise WorkflowNotFoundError('Anexo não encontrado')
        return attachment

    @staticmethod
    async def get_reconciliation(db: AsyncSession) -> SettlementReconciliation:
        customer_received = (
            await db.execute(
                select(func.coalesce(func.sum(Payment.amount_paid), 0)).where(
                    Payment.deleted_at.is_(None),
                    Payment.status == 'paid',
                )
            )
        ).scalar_one()

        settlements = (
            await db.execute(
                select(SettlementObligation).where(
                    SettlementObligation.deleted_at.is_(None),
                    SettlementObligation.status != 'waived',
                )
            )
        ).scalars().all()

        total_due = Decimal('0')
        total_paid = Decimal('0')
        paid_count = partial_count = pending_count = overdue_count = 0

        for settlement in settlements:
            paid = await SettlementService._total_paid(db, settlement.id)
            total_due += settlement.amount_due
            total_paid += paid
            remaining = max(settlement.amount_due - paid, Decimal('0'))
            status, is_overdue = SettlementService._compute_status(
                amount_due=settlement.amount_due,
                amount_paid=paid,
                due_date=settlement.due_date,
                current_status=settlement.status,
            )
            if status == SETTLEMENT_STATUS_PAID or remaining <= 0:
                paid_count += 1
            elif status == SETTLEMENT_STATUS_PARTIAL:
                partial_count += 1
            elif status == SETTLEMENT_STATUS_OVERDUE or is_overdue:
                overdue_count += 1
            else:
                pending_count += 1

        outstanding = max(total_due - total_paid, Decimal('0'))
        return SettlementReconciliation(
            total_received_from_customers=Decimal(str(customer_received)),
            total_owed_to_development_owners=total_due,
            total_already_paid=total_paid,
            outstanding_balance=outstanding,
            obligations_count=len(settlements),
            paid_count=paid_count,
            pending_count=pending_count,
            partial_count=partial_count,
            overdue_count=overdue_count,
        )

    @staticmethod
    async def get_alerts(
        db: AsyncSession,
        *,
        limit: int = 50,
    ) -> list[SettlementAlert]:
        rows = (
            await db.execute(
                select(SettlementObligation)
                .where(
                    SettlementObligation.deleted_at.is_(None),
                    SettlementObligation.status.in_(
                        (
                            SETTLEMENT_STATUS_PENDING,
                            SETTLEMENT_STATUS_PARTIAL,
                            SETTLEMENT_STATUS_OVERDUE,
                        )
                    ),
                )
                .order_by(SettlementObligation.due_date.asc().nullslast())
                .limit(limit)
            )
        ).scalars().all()

        alerts: list[SettlementAlert] = []
        today = date.today()
        for settlement in rows:
            paid = await SettlementService._total_paid(db, settlement.id)
            remaining = max(settlement.amount_due - paid, Decimal('0'))
            if remaining <= 0:
                continue
            days_overdue = None
            if settlement.due_date and settlement.due_date < today:
                days_overdue = (today - settlement.due_date).days
            alerts.append(
                SettlementAlert(
                    settlement_id=settlement.id,
                    lot_code=settlement.lot_code,
                    client_name=settlement.client_name,
                    contract_number=settlement.contract_number,
                    development_name=settlement.development_name or '—',
                    remaining_balance=remaining,
                    due_date=settlement.due_date,
                    days_overdue=days_overdue,
                    status=settlement.status,
                    workflow_instance_id=settlement.workflow_instance_id,
                    workflow_reference=settlement.workflow_reference,
                )
            )
        return alerts

    @staticmethod
    async def get_development_summary(
        db: AsyncSession,
        development_id: UUID,
    ) -> DevelopmentSettlementSummary:
        dev = await db.get(Development, development_id)
        if not dev or dev.deleted_at is not None:
            raise WorkflowNotFoundError('Empreendimento não encontrado')

        rows = (
            await db.execute(
                select(SettlementObligation).where(
                    SettlementObligation.development_id == development_id,
                    SettlementObligation.deleted_at.is_(None),
                )
            )
        ).scalars().all()

        total_due = Decimal('0')
        total_paid = Decimal('0')
        overdue_count = 0
        for settlement in rows:
            paid = await SettlementService._total_paid(db, settlement.id)
            total_due += settlement.amount_due
            total_paid += paid
            remaining = max(settlement.amount_due - paid, Decimal('0'))
            _, is_overdue = SettlementService._compute_status(
                amount_due=settlement.amount_due,
                amount_paid=paid,
                due_date=settlement.due_date,
                current_status=settlement.status,
            )
            if is_overdue and remaining > 0:
                overdue_count += 1

        return DevelopmentSettlementSummary(
            development_id=development_id,
            development_name=dev.name,
            obligations_count=len(rows),
            total_due=total_due,
            total_paid=total_paid,
            outstanding=max(total_due - total_paid, Decimal('0')),
            overdue_count=overdue_count,
        )

    @staticmethod
    async def refresh_overdue_statuses(db: AsyncSession) -> int:
        """Mark pending/partial obligations as overdue when past due date."""
        rows = (
            await db.execute(
                select(SettlementObligation).where(
                    SettlementObligation.deleted_at.is_(None),
                    SettlementObligation.status.in_(
                        (SETTLEMENT_STATUS_PENDING, SETTLEMENT_STATUS_PARTIAL)
                    ),
                    SettlementObligation.due_date.is_not(None),
                    SettlementObligation.due_date < date.today(),
                )
            )
        ).scalars().all()
        updated = 0
        for settlement in rows:
            paid = await SettlementService._total_paid(db, settlement.id)
            if settlement.amount_due - paid > 0:
                settlement.status = SETTLEMENT_STATUS_OVERDUE
                updated += 1
        if updated:
            await db.flush()
        return updated

    @staticmethod
    async def backfill_from_sold_lots(db: AsyncSession) -> int:
        """Create settlements for sold lots missing one (migration helper)."""
        sold_lots = (
            await db.execute(
                select(Lot.id).where(
                    Lot.status == 'sold',
                    Lot.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        created = 0
        for lot_id in sold_lots:
            result = await SettlementService.create_for_sold_lot(db, lot_id=lot_id)
            if result:
                created += 1
        return created

    @staticmethod
    async def migrate_legacy_payments(db: AsyncSession) -> int:
        """Apply legacy aggregate obligation payments FIFO to settlements."""
        obligations = (
            await db.execute(
                select(DevelopmentFinancialObligation).where(
                    DevelopmentFinancialObligation.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        migrated = 0
        from app.models.development_obligation import DevelopmentObligationPayment

        for obligation in obligations:
            payments = (
                await db.execute(
                    select(DevelopmentObligationPayment)
                    .where(
                        DevelopmentObligationPayment.obligation_id == obligation.id,
                        DevelopmentObligationPayment.deleted_at.is_(None),
                    )
                    .order_by(DevelopmentObligationPayment.payment_date)
                )
            ).scalars().all()
            if not payments:
                continue

            lot_events = (
                await db.execute(
                    select(DevelopmentObligationLotEvent)
                    .where(DevelopmentObligationLotEvent.obligation_id == obligation.id)
                    .order_by(DevelopmentObligationLotEvent.recorded_at)
                )
            ).scalars().all()

            for legacy_payment in payments:
                remaining_amount = legacy_payment.amount
                for event in lot_events:
                    if remaining_amount <= 0:
                        break
                    settlement_row = await db.execute(
                        select(SettlementObligation).where(
                            SettlementObligation.lot_id == event.lot_id,
                            SettlementObligation.deleted_at.is_(None),
                        )
                    )
                    settlement = settlement_row.scalar_one_or_none()
                    if not settlement:
                        continue
                    already_paid = await SettlementService._total_paid(db, settlement.id)
                    settlement_remaining = max(
                        settlement.amount_due - already_paid, Decimal('0')
                    )
                    if settlement_remaining <= 0:
                        continue
                    apply_amount = min(remaining_amount, settlement_remaining)
                    db.add(
                        SettlementPayment(
                            settlement_id=settlement.id,
                            payment_date=legacy_payment.payment_date,
                            amount=apply_amount,
                            payment_method=legacy_payment.payment_method,
                            bank=legacy_payment.bank,
                            reference=legacy_payment.reference
                            or f'LEGACY-{legacy_payment.id}',
                            notes=legacy_payment.notes
                            or 'Migrado de obrigação agregada',
                            registered_by_id=legacy_payment.registered_by_id,
                        )
                    )
                    remaining_amount -= apply_amount
                    migrated += 1
                    await SettlementService._refresh_status(db, settlement)
        await db.flush()
        return migrated
