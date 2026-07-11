from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit_service import AuditService
from app.models.post_sale import PostSaleCharge, PostSaleReceipt, PostSaleService
from app.models.workflow import WorkflowInstance
from app.modules.documentation.constants import POST_SALE_SERVICE_STATUSES, POST_SALE_SERVICE_TYPES
from app.modules.post_sale.schemas.service import (
    DuatRequest,
    PostSalePaymentRegister,
    PostSaleServiceCreate,
    PostSaleServiceResponse,
    PostSaleServiceUpdate,
)
from app.modules.workflow.domain.exceptions import WorkflowNotFoundError, WorkflowRuleViolationError


class PostSaleServiceManager:
    @staticmethod
    def _to_response(service: PostSaleService) -> PostSaleServiceResponse:
        return PostSaleServiceResponse(
            id=service.id,
            reference_number=service.reference_number,
            service_type=service.service_type,
            service_type_label=POST_SALE_SERVICE_TYPES.get(service.service_type, service.service_type),
            client_id=service.client_id,
            lot_id=service.lot_id,
            workflow_instance_id=service.workflow_instance_id,
            amount=service.amount,
            responsible_id=service.responsible_id,
            due_date=service.due_date,
            status=service.status,
            status_label=POST_SALE_SERVICE_STATUSES.get(service.status, service.status),
            handled_by_fglc=service.handled_by_fglc,
            notes=service.notes,
            completed_at=service.completed_at,
            created_at=service.created_at,
            charges=[
                {
                    'id': c.id,
                    'charge_number': c.charge_number,
                    'amount_due': c.amount_due,
                    'amount_paid': c.amount_paid,
                    'status': c.status,
                    'paid_at': c.paid_at,
                    'payment_method': c.payment_method,
                    'bank_reference': c.bank_reference,
                }
                for c in service.charges
                if c.deleted_at is None
            ],
        )

    @staticmethod
    async def _next_reference(db: AsyncSession) -> str:
        year = datetime.now(UTC).year
        await db.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': int(f'9{year}')})
        regex = f'^SV-{year}-([0-9]+)$'
        max_seq = (
            await db.execute(
                text(
                    """
                    SELECT COALESCE(
                        MAX(CAST(regexp_replace(reference_number, :regex, '\\1') AS INTEGER)), 0
                    )
                    FROM post_sale_services
                    WHERE reference_number ~ :regex
                    """
                ),
                {'regex': regex},
            )
        ).scalar_one()
        return f'SV-{year}-{(max_seq + 1):04d}'

    @staticmethod
    async def _next_charge_number(db: AsyncSession) -> str:
        year = datetime.now(UTC).year
        await db.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': int(f'8{year}')})
        regex = f'^CB-{year}-([0-9]+)$'
        max_seq = (
            await db.execute(
                text(
                    """
                    SELECT COALESCE(
                        MAX(CAST(regexp_replace(charge_number, :regex, '\\1') AS INTEGER)), 0
                    )
                    FROM post_sale_charges
                    WHERE charge_number ~ :regex
                    """
                ),
                {'regex': regex},
            )
        ).scalar_one()
        return f'CB-{year}-{(max_seq + 1):04d}'

    @staticmethod
    async def _next_receipt_number(db: AsyncSession) -> str:
        year = datetime.now(UTC).year
        await db.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': int(f'7{year}')})
        regex = f'^RS-{year}-([0-9]+)$'
        max_seq = (
            await db.execute(
                text(
                    """
                    SELECT COALESCE(
                        MAX(CAST(regexp_replace(receipt_number, :regex, '\\1') AS INTEGER)), 0
                    )
                    FROM post_sale_receipts
                    WHERE receipt_number ~ :regex
                    """
                ),
                {'regex': regex},
            )
        ).scalar_one()
        return f'RS-{year}-{(max_seq + 1):04d}'

    @staticmethod
    async def _get_service(db: AsyncSession, service_id: UUID) -> PostSaleService:
        result = await db.execute(
            select(PostSaleService)
            .options(selectinload(PostSaleService.charges))
            .where(PostSaleService.id == service_id, PostSaleService.deleted_at.is_(None))
        )
        service = result.scalar_one_or_none()
        if not service:
            raise WorkflowNotFoundError('Serviço não encontrado')
        return service

    @staticmethod
    async def _create_charge_if_needed(
        db: AsyncSession, service: PostSaleService
    ) -> PostSaleCharge | None:
        if service.amount <= 0:
            if service.handled_by_fglc and service.status == 'requested':
                service.status = 'in_progress'
            return None
        charge = PostSaleCharge(
            service_id=service.id,
            charge_number=await PostSaleServiceManager._next_charge_number(db),
            amount_due=service.amount,
            status='pending',
        )
        db.add(charge)
        service.status = 'pending_payment'
        await db.flush()
        return charge

    @staticmethod
    async def create(
        db: AsyncSession,
        data: PostSaleServiceCreate,
        *,
        user_id: UUID | None,
    ) -> PostSaleServiceResponse:
        if data.service_type not in POST_SALE_SERVICE_TYPES:
            raise WorkflowRuleViolationError('Tipo de serviço inválido')
        status = 'requested' if data.handled_by_fglc else 'registered'
        service = PostSaleService(
            reference_number=await PostSaleServiceManager._next_reference(db),
            service_type=data.service_type,
            client_id=data.client_id,
            lot_id=data.lot_id,
            workflow_instance_id=data.workflow_instance_id,
            amount=Decimal(str(data.amount)),
            responsible_id=data.responsible_id,
            due_date=data.due_date,
            status=status,
            handled_by_fglc=data.handled_by_fglc,
            notes=data.notes,
            created_by_id=user_id,
        )
        db.add(service)
        await db.flush()
        await PostSaleServiceManager._create_charge_if_needed(db, service)
        await AuditService.log(
            db,
            user_id=user_id,
            action='post_sale_service.create',
            entity_name='post_sale_service',
            entity_id=service.id,
            new_values={'service_type': data.service_type, 'handled_by_fglc': data.handled_by_fglc},
        )
        return PostSaleServiceManager._to_response(
            await PostSaleServiceManager._get_service(db, service.id)
        )

    @staticmethod
    async def request_duat(
        db: AsyncSession,
        data: DuatRequest,
        *,
        user_id: UUID | None,
    ) -> PostSaleServiceResponse:
        workflow = await db.get(WorkflowInstance, data.workflow_instance_id)
        if not workflow or workflow.deleted_at is not None:
            raise WorkflowNotFoundError('Negócio não encontrado')
        if not workflow.client_id or not workflow.lot_id:
            raise WorkflowRuleViolationError('Negócio sem cliente ou lote associado')
        payload = PostSaleServiceCreate(
            service_type='duat',
            client_id=workflow.client_id,
            lot_id=workflow.lot_id,
            workflow_instance_id=workflow.id,
            amount=data.amount,
            due_date=data.due_date,
            handled_by_fglc=data.handled_by_fglc,
            notes=data.notes,
        )
        return await PostSaleServiceManager.create(db, payload, user_id=user_id)

    @staticmethod
    async def list_services(
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 50,
        status: str | None = None,
        service_type: str | None = None,
    ) -> tuple[list[PostSaleServiceResponse], int]:
        query = (
            select(PostSaleService)
            .options(selectinload(PostSaleService.charges))
            .where(PostSaleService.deleted_at.is_(None))
            .order_by(PostSaleService.created_at.desc())
        )
        if status:
            query = query.where(PostSaleService.status == status)
        if service_type:
            query = query.where(PostSaleService.service_type == service_type)
        total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
        rows = (await db.execute(query.offset(skip).limit(limit))).scalars().all()
        return [PostSaleServiceManager._to_response(s) for s in rows], total

    @staticmethod
    async def register_payment(
        db: AsyncSession,
        service_id: UUID,
        data: PostSalePaymentRegister,
        *,
        user_id: UUID | None,
    ) -> PostSaleServiceResponse:
        service = await PostSaleServiceManager._get_service(db, service_id)
        pending = [c for c in service.charges if c.deleted_at is None and c.status == 'pending']
        if not pending:
            raise WorkflowRuleViolationError('Não há cobrança pendente')
        charge = pending[0]
        amount = Decimal(str(data.amount_paid))
        if amount <= 0:
            raise WorkflowRuleViolationError('Valor inválido')
        if amount < charge.amount_due:
            raise WorkflowRuleViolationError('Pagamento parcial não suportado em serviços pós-venda')
        now = datetime.now(UTC)
        charge.amount_paid = amount
        charge.status = 'paid'
        charge.paid_at = now
        charge.payment_method = data.payment_method
        charge.bank_reference = data.bank_reference
        receipt = PostSaleReceipt(
            charge_id=charge.id,
            receipt_number=await PostSaleServiceManager._next_receipt_number(db),
            amount=amount,
            issued_at=now,
            issued_by_id=user_id,
            notes=data.notes,
        )
        db.add(receipt)
        service.status = 'in_progress'
        await db.flush()
        await AuditService.log(
            db,
            user_id=user_id,
            action='post_sale_service.payment',
            entity_name='post_sale_service',
            entity_id=service.id,
            new_values={'amount': str(amount), 'charge_id': str(charge.id)},
        )
        return PostSaleServiceManager._to_response(
            await PostSaleServiceManager._get_service(db, service.id)
        )

    @staticmethod
    async def close_service(
        db: AsyncSession,
        service_id: UUID,
        *,
        user_id: UUID | None,
    ) -> PostSaleServiceResponse:
        service = await PostSaleServiceManager._get_service(db, service_id)
        if service.status in {'completed', 'cancelled'}:
            return PostSaleServiceManager._to_response(service)
        unpaid = [c for c in service.charges if c.deleted_at is None and c.status == 'pending']
        if unpaid:
            raise WorkflowRuleViolationError('Serviço com cobrança pendente não pode ser concluído')
        service.status = 'completed'
        service.completed_at = datetime.now(UTC)
        await db.flush()
        await AuditService.log(
            db,
            user_id=user_id,
            action='post_sale_service.close',
            entity_name='post_sale_service',
            entity_id=service.id,
            new_values={'status': 'completed'},
        )
        return PostSaleServiceManager._to_response(
            await PostSaleServiceManager._get_service(db, service.id)
        )

    @staticmethod
    async def update(
        db: AsyncSession,
        service_id: UUID,
        data: PostSaleServiceUpdate,
        *,
        user_id: UUID | None,
    ) -> PostSaleServiceResponse:
        service = await PostSaleServiceManager._get_service(db, service_id)
        updates = data.model_dump(exclude_unset=True)
        for field, value in updates.items():
            setattr(service, field, value)
        await db.flush()
        return PostSaleServiceManager._to_response(service)

    @staticmethod
    async def dashboard_counts(db: AsyncSession) -> dict[str, int | Decimal]:
        pending = (
            await db.execute(
                select(func.count()).select_from(PostSaleService).where(
                    PostSaleService.deleted_at.is_(None),
                    PostSaleService.status.in_(('requested', 'pending_payment', 'in_progress')),
                )
            )
        ).scalar_one()
        duat_active = (
            await db.execute(
                select(func.count()).select_from(PostSaleService).where(
                    PostSaleService.deleted_at.is_(None),
                    PostSaleService.service_type == 'duat',
                    PostSaleService.status.in_(('requested', 'pending_payment', 'in_progress')),
                )
            )
        ).scalar_one()
        revenue = (
            await db.execute(
                select(func.coalesce(func.sum(PostSaleReceipt.amount), 0)).where(
                    PostSaleReceipt.deleted_at.is_(None),
                    PostSaleReceipt.status == 'issued',
                )
            )
        ).scalar_one()
        return {
            'pending_services_count': pending,
            'duat_in_progress_count': duat_active,
            'post_sale_revenue': Decimal(str(revenue)),
        }
