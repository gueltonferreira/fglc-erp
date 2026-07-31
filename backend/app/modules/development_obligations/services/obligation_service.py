from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit_service import AuditService
from app.core.config import settings
from app.models.development_obligation import (
    DevelopmentFinancialObligation,
    DevelopmentObligationLotEvent,
    DevelopmentObligationPayment,
    DevelopmentObligationPaymentAttachment,
)
from app.models.real_estate import Development, Lot, User
from app.modules.development_obligations.constants import (
    ALLOWED_ATTACHMENT_EXTENSIONS,
    ALLOWED_ATTACHMENT_MIME,
    CALCULATION_RULE_FIXED_PER_SOLD_LOT,
    CALCULATION_RULE_TYPES,
    MAX_ATTACHMENT_BYTES,
    OBLIGATION_STATUSES,
    PAYMENT_METHODS,
)
from app.modules.development_obligations.schemas.obligation import (
    FixedPerSoldLotRuleConfig,
    ObligationBalance,
    ObligationCreate,
    ObligationPaymentCreate,
    ObligationPaymentResponse,
    ObligationResponse,
    ObligationSummary,
    ObligationUpdate,
    DevelopmentObligationDashboard,
    ObligationAttachmentResponse,
)
from app.modules.workflow.domain.exceptions import WorkflowNotFoundError, WorkflowRuleViolationError


class DevelopmentObligationService:
    @staticmethod
    def _validate_rule_config(rule_type: str, rule_config: dict) -> dict:
        if rule_type == CALCULATION_RULE_FIXED_PER_SOLD_LOT:
            parsed = FixedPerSoldLotRuleConfig.model_validate(rule_config)
            return {'amount_per_lot': str(parsed.amount_per_lot)}
        raise WorkflowRuleViolationError('Tipo de regra de cálculo não suportado')

    @staticmethod
    def _amount_per_lot(obligation: DevelopmentFinancialObligation) -> Decimal:
        if obligation.calculation_rule_type == CALCULATION_RULE_FIXED_PER_SOLD_LOT:
            raw = (obligation.rule_config or {}).get('amount_per_lot', '0')
            return Decimal(str(raw))
        return Decimal('0')

    @staticmethod
    async def _count_sold_lots(db: AsyncSession, development_id: UUID) -> int:
        result = await db.execute(
            select(func.count())
            .select_from(Lot)
            .where(
                Lot.development_id == development_id,
                Lot.status == 'sold',
                Lot.deleted_at.is_(None),
            )
        )
        return int(result.scalar_one())

    @staticmethod
    async def _total_paid(db: AsyncSession, obligation_id: UUID) -> Decimal:
        result = await db.execute(
            select(func.coalesce(func.sum(DevelopmentObligationPayment.amount), 0)).where(
                DevelopmentObligationPayment.obligation_id == obligation_id,
                DevelopmentObligationPayment.deleted_at.is_(None),
            )
        )
        return Decimal(str(result.scalar_one()))

    @staticmethod
    async def compute_balance(
        db: AsyncSession,
        obligation: DevelopmentFinancialObligation,
    ) -> ObligationBalance:
        sold_lots_count = await DevelopmentObligationService._count_sold_lots(
            db, obligation.development_id
        )
        amount_per_lot = DevelopmentObligationService._amount_per_lot(obligation)
        total_due = amount_per_lot * sold_lots_count
        total_paid = await DevelopmentObligationService._total_paid(db, obligation.id)
        outstanding = max(total_due - total_paid, Decimal('0'))
        return ObligationBalance(
            sold_lots_count=sold_lots_count,
            amount_per_lot=amount_per_lot,
            total_due=total_due,
            total_paid=total_paid,
            outstanding=outstanding,
        )

    @staticmethod
    async def _get_obligation(db: AsyncSession, obligation_id: UUID) -> DevelopmentFinancialObligation:
        result = await db.execute(
            select(DevelopmentFinancialObligation)
            .options(selectinload(DevelopmentFinancialObligation.development))
            .where(
                DevelopmentFinancialObligation.id == obligation_id,
                DevelopmentFinancialObligation.deleted_at.is_(None),
            )
        )
        obligation = result.scalar_one_or_none()
        if not obligation:
            raise WorkflowNotFoundError('Obrigação financeira não encontrada')
        return obligation

    @staticmethod
    async def _user_name(db: AsyncSession, user_id: UUID | None) -> str | None:
        if not user_id:
            return None
        user = await db.get(User, user_id)
        return user.full_name if user else None

    @staticmethod
    async def _to_response(
        db: AsyncSession,
        obligation: DevelopmentFinancialObligation,
    ) -> ObligationResponse:
        balance = await DevelopmentObligationService.compute_balance(db, obligation)
        return ObligationResponse(
            id=obligation.id,
            name=obligation.name,
            development_id=obligation.development_id,
            development_name=obligation.development.name if obligation.development else '—',
            description=obligation.description,
            status=obligation.status,
            status_label=OBLIGATION_STATUSES.get(obligation.status, obligation.status),
            calculation_rule_type=obligation.calculation_rule_type,
            calculation_rule_label=CALCULATION_RULE_TYPES.get(
                obligation.calculation_rule_type, obligation.calculation_rule_type
            ),
            rule_config=obligation.rule_config or {},
            created_by_id=obligation.created_by_id,
            updated_by_id=obligation.updated_by_id,
            created_at=obligation.created_at,
            updated_at=obligation.updated_at,
            balance=balance,
        )

    @staticmethod
    async def list_obligations(
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 50,
        development_id: UUID | None = None,
        status: str | None = None,
    ) -> tuple[list[ObligationResponse], int]:
        filters = [DevelopmentFinancialObligation.deleted_at.is_(None)]
        if development_id:
            filters.append(DevelopmentFinancialObligation.development_id == development_id)
        if status:
            filters.append(DevelopmentFinancialObligation.status == status)

        total = (
            await db.execute(
                select(func.count()).select_from(DevelopmentFinancialObligation).where(*filters)
            )
        ).scalar_one()

        rows = (
            await db.execute(
                select(DevelopmentFinancialObligation)
                .options(selectinload(DevelopmentFinancialObligation.development))
                .where(*filters)
                .order_by(DevelopmentFinancialObligation.name)
                .offset(skip)
                .limit(limit)
            )
        ).scalars().all()

        items = [await DevelopmentObligationService._to_response(db, row) for row in rows]
        return items, int(total)

    @staticmethod
    async def get_obligation(db: AsyncSession, obligation_id: UUID) -> ObligationResponse:
        obligation = await DevelopmentObligationService._get_obligation(db, obligation_id)
        return await DevelopmentObligationService._to_response(db, obligation)

    @staticmethod
    async def create_obligation(
        db: AsyncSession,
        payload: ObligationCreate,
        *,
        user_id: UUID | None,
    ) -> ObligationResponse:
        dev = await db.get(Development, payload.development_id)
        if not dev or dev.deleted_at is not None:
            raise WorkflowRuleViolationError('Empreendimento não encontrado')

        rule_config = DevelopmentObligationService._validate_rule_config(
            payload.calculation_rule_type, payload.rule_config
        )

        obligation = DevelopmentFinancialObligation(
            development_id=payload.development_id,
            name=payload.name.strip(),
            description=payload.description,
            status=payload.status,
            calculation_rule_type=payload.calculation_rule_type,
            rule_config=rule_config,
            created_by_id=user_id,
            updated_by_id=user_id,
        )
        db.add(obligation)
        await db.flush()

        await AuditService.log(
            db,
            user_id=user_id,
            action='development_obligation.create',
            entity_name='development_financial_obligation',
            entity_id=obligation.id,
            new_values={
                'name': obligation.name,
                'development_id': str(obligation.development_id),
                'calculation_rule_type': obligation.calculation_rule_type,
                'rule_config': rule_config,
            },
        )

        await DevelopmentObligationService.sync_for_development(
            db, obligation.development_id, trigger_lot_id=None, user_id=user_id
        )
        return await DevelopmentObligationService._to_response(db, obligation)

    @staticmethod
    async def update_obligation(
        db: AsyncSession,
        obligation_id: UUID,
        payload: ObligationUpdate,
        *,
        user_id: UUID | None,
    ) -> ObligationResponse:
        obligation = await DevelopmentObligationService._get_obligation(db, obligation_id)
        old_values = {
            'name': obligation.name,
            'status': obligation.status,
            'calculation_rule_type': obligation.calculation_rule_type,
            'rule_config': obligation.rule_config,
        }

        if payload.name is not None:
            obligation.name = payload.name.strip()
        if payload.description is not None:
            obligation.description = payload.description
        if payload.status is not None:
            obligation.status = payload.status
        if payload.calculation_rule_type is not None:
            obligation.calculation_rule_type = payload.calculation_rule_type
        if payload.rule_config is not None:
            rule_type = payload.calculation_rule_type or obligation.calculation_rule_type
            obligation.rule_config = DevelopmentObligationService._validate_rule_config(
                rule_type, payload.rule_config
            )
        obligation.updated_by_id = user_id
        await db.flush()

        await AuditService.log(
            db,
            user_id=user_id,
            action='development_obligation.update',
            entity_name='development_financial_obligation',
            entity_id=obligation.id,
            old_values=old_values,
            new_values={
                'name': obligation.name,
                'status': obligation.status,
                'calculation_rule_type': obligation.calculation_rule_type,
                'rule_config': obligation.rule_config,
            },
        )
        return await DevelopmentObligationService._to_response(db, obligation)

    @staticmethod
    async def delete_obligation(
        db: AsyncSession,
        obligation_id: UUID,
        *,
        user_id: UUID | None,
    ) -> None:
        obligation = await DevelopmentObligationService._get_obligation(db, obligation_id)
        obligation.soft_delete()
        obligation.updated_by_id = user_id
        await db.flush()
        await AuditService.log(
            db,
            user_id=user_id,
            action='development_obligation.delete',
            entity_name='development_financial_obligation',
            entity_id=obligation.id,
            old_values={'name': obligation.name},
        )

    @staticmethod
    async def list_payments(
        db: AsyncSession,
        obligation_id: UUID,
    ) -> list[ObligationPaymentResponse]:
        await DevelopmentObligationService._get_obligation(db, obligation_id)
        result = await db.execute(
            select(DevelopmentObligationPayment)
            .options(selectinload(DevelopmentObligationPayment.attachments))
            .where(
                DevelopmentObligationPayment.obligation_id == obligation_id,
                DevelopmentObligationPayment.deleted_at.is_(None),
            )
            .order_by(DevelopmentObligationPayment.payment_date.desc(), DevelopmentObligationPayment.created_at.desc())
        )
        payments = result.scalars().all()
        responses: list[ObligationPaymentResponse] = []
        for payment in payments:
            responses.append(await DevelopmentObligationService._payment_to_response(db, payment))
        return responses

    @staticmethod
    async def _payment_to_response(
        db: AsyncSession,
        payment: DevelopmentObligationPayment,
    ) -> ObligationPaymentResponse:
        return ObligationPaymentResponse(
            id=payment.id,
            payment_date=payment.payment_date,
            amount=payment.amount,
            payment_method=payment.payment_method,
            payment_method_label=PAYMENT_METHODS.get(payment.payment_method, payment.payment_method),
            bank=payment.bank,
            reference=payment.reference,
            notes=payment.notes,
            registered_by_id=payment.registered_by_id,
            registered_by_name=await DevelopmentObligationService._user_name(
                db, payment.registered_by_id
            ),
            created_at=payment.created_at,
            attachments=[
                ObligationAttachmentResponse(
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
    async def register_payment(
        db: AsyncSession,
        obligation_id: UUID,
        payload: ObligationPaymentCreate,
        *,
        user_id: UUID | None,
    ) -> ObligationPaymentResponse:
        obligation = await DevelopmentObligationService._get_obligation(db, obligation_id)
        if obligation.status != 'active':
            raise WorkflowRuleViolationError('Obrigação inactiva — não é possível registar pagamentos')

        balance = await DevelopmentObligationService.compute_balance(db, obligation)
        if balance.outstanding <= 0 and balance.total_due > 0:
            raise WorkflowRuleViolationError('Obrigação já está integralmente paga')
        if balance.total_due > 0 and payload.amount > balance.outstanding:
            raise WorkflowRuleViolationError(
                f'Valor excede o saldo em dívida ({balance.outstanding})'
            )

        payment = DevelopmentObligationPayment(
            obligation_id=obligation.id,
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

        await AuditService.log(
            db,
            user_id=user_id,
            action='development_obligation.payment',
            entity_name='development_obligation_payment',
            entity_id=payment.id,
            new_values={
                'obligation_id': str(obligation.id),
                'amount': str(payment.amount),
                'payment_date': payment.payment_date.isoformat(),
                'payment_method': payment.payment_method,
            },
        )
        return ObligationPaymentResponse(
            id=payment.id,
            payment_date=payment.payment_date,
            amount=payment.amount,
            payment_method=payment.payment_method,
            payment_method_label=PAYMENT_METHODS.get(payment.payment_method, payment.payment_method),
            bank=payment.bank,
            reference=payment.reference,
            notes=payment.notes,
            registered_by_id=payment.registered_by_id,
            registered_by_name=await DevelopmentObligationService._user_name(
                db, payment.registered_by_id
            ),
            created_at=payment.created_at,
            attachments=[],
        )

    @staticmethod
    def _validate_attachment(file_name: str, mime_type: str | None, content: bytes) -> None:
        if len(content) > MAX_ATTACHMENT_BYTES:
            raise WorkflowRuleViolationError('Ficheiro excede o tamanho máximo permitido (10 MB)')
        ext = Path(file_name).suffix.lower()
        if ext not in ALLOWED_ATTACHMENT_EXTENSIONS:
            raise WorkflowRuleViolationError('Extensão de ficheiro não permitida')
        if mime_type and mime_type not in ALLOWED_ATTACHMENT_MIME:
            raise WorkflowRuleViolationError('Tipo de ficheiro não permitido')

    @staticmethod
    def _store_attachment(file_name: str, content: bytes) -> tuple[str, str]:
        ext = Path(file_name).suffix.lower()
        stored_name = f'{uuid4()}{ext}'
        relative_path = f'development-obligations/{stored_name}'
        full_path = Path(settings.upload_dir) / relative_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_bytes(content)
        return stored_name, relative_path

    @staticmethod
    async def add_payment_attachment(
        db: AsyncSession,
        payment_id: UUID,
        *,
        file_name: str,
        file_content: bytes,
        mime_type: str | None,
        user_id: UUID | None,
    ) -> ObligationAttachmentResponse:
        result = await db.execute(
            select(DevelopmentObligationPayment)
            .options(selectinload(DevelopmentObligationPayment.attachments))
            .where(
                DevelopmentObligationPayment.id == payment_id,
                DevelopmentObligationPayment.deleted_at.is_(None),
            )
        )
        payment = result.scalar_one_or_none()
        if not payment:
            raise WorkflowNotFoundError('Pagamento não encontrado')

        DevelopmentObligationService._validate_attachment(file_name, mime_type, file_content)
        _, relative_path = DevelopmentObligationService._store_attachment(file_name, file_content)
        attachment = DevelopmentObligationPaymentAttachment(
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
            action='development_obligation.attachment_upload',
            entity_name='development_obligation_payment_attachment',
            entity_id=attachment.id,
            new_values={
                'payment_id': str(payment.id),
                'file_name': file_name,
                'file_size': len(file_content),
            },
        )
        return ObligationAttachmentResponse(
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
    ) -> DevelopmentObligationPaymentAttachment:
        result = await db.execute(
            select(DevelopmentObligationPaymentAttachment).where(
                DevelopmentObligationPaymentAttachment.id == attachment_id,
                DevelopmentObligationPaymentAttachment.deleted_at.is_(None),
            )
        )
        attachment = result.scalar_one_or_none()
        if not attachment:
            raise WorkflowNotFoundError('Anexo não encontrado')
        return attachment

    @staticmethod
    async def get_development_dashboard(
        db: AsyncSession,
        development_id: UUID,
    ) -> DevelopmentObligationDashboard:
        dev = await db.get(Development, development_id)
        if not dev or dev.deleted_at is not None:
            raise WorkflowNotFoundError('Empreendimento não encontrado')

        result = await db.execute(
            select(DevelopmentFinancialObligation)
            .options(selectinload(DevelopmentFinancialObligation.development))
            .where(
                DevelopmentFinancialObligation.development_id == development_id,
                DevelopmentFinancialObligation.deleted_at.is_(None),
                DevelopmentFinancialObligation.status == 'active',
            )
            .order_by(DevelopmentFinancialObligation.name)
        )
        obligations = result.scalars().all()
        summaries: list[ObligationSummary] = []
        for obligation in obligations:
            balance = await DevelopmentObligationService.compute_balance(db, obligation)
            summaries.append(
                ObligationSummary(
                    obligation_id=obligation.id,
                    name=obligation.name,
                    development_id=obligation.development_id,
                    development_name=dev.name,
                    status=obligation.status,
                    total_due=balance.total_due,
                    total_paid=balance.total_paid,
                    outstanding=balance.outstanding,
                    sold_lots_count=balance.sold_lots_count,
                    amount_per_lot=balance.amount_per_lot,
                )
            )
        return DevelopmentObligationDashboard(
            development_id=development_id,
            development_name=dev.name,
            obligations=summaries,
        )

    @staticmethod
    async def sync_for_lot(
        db: AsyncSession,
        lot_id: UUID,
        *,
        user_id: UUID | None = None,
    ) -> None:
        lot = await db.get(Lot, lot_id)
        if not lot or lot.deleted_at is not None:
            return
        await DevelopmentObligationService.sync_for_development(
            db, lot.development_id, trigger_lot_id=lot_id, user_id=user_id
        )

    @staticmethod
    async def sync_for_development(
        db: AsyncSession,
        development_id: UUID,
        *,
        trigger_lot_id: UUID | None,
        user_id: UUID | None = None,
    ) -> None:
        result = await db.execute(
            select(DevelopmentFinancialObligation).where(
                DevelopmentFinancialObligation.development_id == development_id,
                DevelopmentFinancialObligation.deleted_at.is_(None),
                DevelopmentFinancialObligation.status == 'active',
            )
        )
        obligations = result.scalars().all()
        if not obligations:
            return

        for obligation in obligations:
            if trigger_lot_id and obligation.calculation_rule_type == CALCULATION_RULE_FIXED_PER_SOLD_LOT:
                lot = await db.get(Lot, trigger_lot_id)
                if lot and lot.status == 'sold':
                    existing = await db.execute(
                        select(DevelopmentObligationLotEvent).where(
                            DevelopmentObligationLotEvent.obligation_id == obligation.id,
                            DevelopmentObligationLotEvent.lot_id == trigger_lot_id,
                        )
                    )
                    if existing.scalar_one_or_none() is None:
                        amount = DevelopmentObligationService._amount_per_lot(obligation)
                        db.add(
                            DevelopmentObligationLotEvent(
                                obligation_id=obligation.id,
                                lot_id=trigger_lot_id,
                                event_type='lot_sold',
                                amount_added=amount,
                                recorded_at=datetime.now(UTC),
                            )
                        )
                        await AuditService.log(
                            db,
                            user_id=user_id,
                            action='development_obligation.lot_sold_sync',
                            entity_name='development_financial_obligation',
                            entity_id=obligation.id,
                            new_values={
                                'lot_id': str(trigger_lot_id),
                                'amount_added': str(amount),
                                'development_id': str(development_id),
                            },
                        )
            await db.flush()

    @staticmethod
    async def backfill_lot_events(db: AsyncSession, obligation_id: UUID) -> int:
        """Record lot events for all currently sold lots (idempotent)."""
        obligation = await DevelopmentObligationService._get_obligation(db, obligation_id)
        sold_lots = (
            await db.execute(
                select(Lot.id).where(
                    Lot.development_id == obligation.development_id,
                    Lot.status == 'sold',
                    Lot.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        created = 0
        amount = DevelopmentObligationService._amount_per_lot(obligation)
        for lot_id in sold_lots:
            existing = await db.execute(
                select(DevelopmentObligationLotEvent).where(
                    DevelopmentObligationLotEvent.obligation_id == obligation.id,
                    DevelopmentObligationLotEvent.lot_id == lot_id,
                )
            )
            if existing.scalar_one_or_none() is None:
                db.add(
                    DevelopmentObligationLotEvent(
                        obligation_id=obligation.id,
                        lot_id=lot_id,
                        event_type='lot_sold',
                        amount_added=amount,
                        recorded_at=datetime.now(UTC),
                    )
                )
                created += 1
        await db.flush()
        return created
