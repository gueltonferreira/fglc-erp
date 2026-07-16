from datetime import UTC, date, datetime
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit_service import AuditService
from app.core.config import settings
from app.models.post_sale import (
    SaleDocumentationAttachment,
    SaleDocumentationEvent,
    SaleDocumentationItem,
)
from app.modules.documentation.constants import (
    ALLOWED_DOCUMENT_UPLOAD_EXTENSIONS,
    ALLOWED_DOCUMENT_UPLOAD_MIME,
    SALE_DOCUMENT_STATUSES,
    SALE_DOCUMENT_TYPES,
)
from app.modules.documentation.schemas.documentation import (
    SaleDocumentationAttach,
    SaleDocumentationCreate,
    SaleDocumentationIssue,
    SaleDocumentationItemResponse,
    SaleDocumentationReissue,
    SaleDocumentationUpdate,
)
from app.modules.workflow.domain.exceptions import WorkflowNotFoundError, WorkflowRuleViolationError


class SaleDocumentationService:
    @staticmethod
    def _to_response(item: SaleDocumentationItem) -> SaleDocumentationItemResponse:
        return SaleDocumentationItemResponse(
            id=item.id,
            workflow_instance_id=item.workflow_instance_id,
            contract_id=item.contract_id,
            document_type=item.document_type,
            document_type_label=SALE_DOCUMENT_TYPES.get(item.document_type, item.document_type),
            status=item.status,
            status_label=SALE_DOCUMENT_STATUSES.get(item.status, item.status),
            reference_number=item.reference_number,
            version=item.version,
            issued_at=item.issued_at,
            issued_by_id=item.issued_by_id,
            responsible_id=item.responsible_id,
            notes=item.notes,
            metadata_json=item.metadata_json,
            created_at=item.created_at,
            updated_at=item.updated_at,
            attachments=[
                {
                    'id': a.id,
                    'file_name': a.file_name,
                    'file_path': a.file_path,
                    'mime_type': a.mime_type,
                    'file_size': a.file_size,
                    'version': a.version,
                    'uploaded_by_id': a.uploaded_by_id,
                    'created_at': a.created_at,
                }
                for a in item.attachments
                if a.deleted_at is None
            ],
            events=[
                {
                    'id': e.id,
                    'event_type': e.event_type,
                    'user_id': e.user_id,
                    'notes': e.notes,
                    'metadata_json': e.metadata_json,
                    'created_at': e.created_at,
                }
                for e in item.events
                if e.deleted_at is None
            ],
        )

    @staticmethod
    async def _get_item(db: AsyncSession, item_id: UUID) -> SaleDocumentationItem:
        result = await db.execute(
            select(SaleDocumentationItem)
            .options(
                selectinload(SaleDocumentationItem.attachments),
                selectinload(SaleDocumentationItem.events),
            )
            .where(SaleDocumentationItem.id == item_id, SaleDocumentationItem.deleted_at.is_(None))
        )
        item = result.scalar_one_or_none()
        if not item:
            raise WorkflowNotFoundError('Documento não encontrado')
        return item

    @staticmethod
    async def _log_event(
        db: AsyncSession,
        item: SaleDocumentationItem,
        *,
        event_type: str,
        user_id: UUID | None,
        notes: str | None = None,
        metadata: dict | None = None,
    ) -> None:
        db.add(
            SaleDocumentationEvent(
                documentation_item_id=item.id,
                event_type=event_type,
                user_id=user_id,
                notes=notes,
                metadata_json=metadata,
            )
        )
        await db.flush()

    @staticmethod
    async def count_registered_for_workflow(db: AsyncSession, workflow_id: UUID) -> int:
        """Conta documentos que desbloqueiam a conclusão (exclui documento de reserva)."""
        result = await db.execute(
            select(func.count())
            .select_from(SaleDocumentationItem)
            .where(
                SaleDocumentationItem.workflow_instance_id == workflow_id,
                SaleDocumentationItem.deleted_at.is_(None),
                SaleDocumentationItem.status.in_(('issued', 'reissued')),
                SaleDocumentationItem.document_type != 'reservation',
            )
        )
        return int(result.scalar_one())

    @staticmethod
    def _validate_upload(file_name: str, mime_type: str | None, content: bytes) -> None:
        if not content:
            raise WorkflowRuleViolationError('Ficheiro vazio')
        if len(content) > 10 * 1024 * 1024:
            raise WorkflowRuleViolationError('Ficheiro excede o limite de 10 MB')
        ext = Path(file_name).suffix.lower()
        if ext not in ALLOWED_DOCUMENT_UPLOAD_EXTENSIONS:
            raise WorkflowRuleViolationError('Apenas ficheiros PDF, JPG ou PNG são aceites')
        if mime_type and mime_type not in ALLOWED_DOCUMENT_UPLOAD_MIME:
            raise WorkflowRuleViolationError('Tipo de ficheiro não permitido')

    @staticmethod
    def _store_upload(file_name: str, content: bytes) -> tuple[str, str]:
        ext = Path(file_name).suffix.lower()
        stored_name = f'{uuid4()}{ext}'
        relative_path = f'documentation/{stored_name}'
        full_path = Path(settings.upload_dir) / relative_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_bytes(content)
        return stored_name, relative_path

    @staticmethod
    async def register(
        db: AsyncSession,
        workflow_id: UUID,
        *,
        document_type: str,
        reference_number: str | None,
        issued_at: date,
        notes: str | None,
        file_name: str,
        file_content: bytes,
        mime_type: str | None,
        user_id: UUID | None,
    ) -> SaleDocumentationItemResponse:
        if document_type not in SALE_DOCUMENT_TYPES:
            raise WorkflowRuleViolationError('Tipo de documento inválido')
        SaleDocumentationService._validate_upload(file_name, mime_type, file_content)

        item = SaleDocumentationItem(
            workflow_instance_id=workflow_id,
            document_type=document_type,
            status='issued',
            reference_number=reference_number,
            issued_at=datetime.combine(issued_at, datetime.min.time(), tzinfo=UTC),
            issued_by_id=user_id,
            notes=notes,
        )
        db.add(item)
        await db.flush()
        await SaleDocumentationService._log_event(db, item, event_type='created', user_id=user_id)
        await SaleDocumentationService._log_event(db, item, event_type='issued', user_id=user_id)

        stored_name, relative_path = SaleDocumentationService._store_upload(file_name, file_content)
        attachment = SaleDocumentationAttachment(
            documentation_item_id=item.id,
            file_name=Path(file_name).name,
            file_path=relative_path,
            mime_type=mime_type,
            file_size=len(file_content),
            version=item.version,
            uploaded_by_id=user_id,
        )
        db.add(attachment)
        await db.flush()
        await SaleDocumentationService._log_event(
            db, item, event_type='attachment_added', user_id=user_id, notes=stored_name
        )
        await AuditService.log(
            db,
            user_id=user_id,
            action='sale_documentation.register',
            entity_name='sale_documentation_item',
            entity_id=item.id,
            new_values={
                'document_type': document_type,
                'workflow_instance_id': str(workflow_id),
                'reference_number': reference_number,
                'file_path': relative_path,
            },
        )
        return SaleDocumentationService._to_response(
            await SaleDocumentationService._get_item(db, item.id)
        )

    @staticmethod
    async def list_for_workflow(db: AsyncSession, workflow_id: UUID) -> list[SaleDocumentationItemResponse]:
        result = await db.execute(
            select(SaleDocumentationItem)
            .options(
                selectinload(SaleDocumentationItem.attachments),
                selectinload(SaleDocumentationItem.events),
            )
            .where(
                SaleDocumentationItem.workflow_instance_id == workflow_id,
                SaleDocumentationItem.deleted_at.is_(None),
            )
            .order_by(SaleDocumentationItem.created_at.asc())
        )
        return [SaleDocumentationService._to_response(i) for i in result.scalars().all()]

    @staticmethod
    async def create(
        db: AsyncSession,
        workflow_id: UUID,
        data: SaleDocumentationCreate,
        *,
        user_id: UUID | None,
        contract_id: UUID | None = None,
    ) -> SaleDocumentationItemResponse:
        if data.document_type not in SALE_DOCUMENT_TYPES:
            raise WorkflowRuleViolationError('Tipo de documento inválido')
        item = SaleDocumentationItem(
            workflow_instance_id=workflow_id,
            contract_id=contract_id,
            document_type=data.document_type,
            status='draft',
            responsible_id=data.responsible_id,
            notes=data.notes,
            metadata_json=data.metadata_json,
        )
        db.add(item)
        await db.flush()
        await SaleDocumentationService._log_event(db, item, event_type='created', user_id=user_id)
        await AuditService.log(
            db,
            user_id=user_id,
            action='sale_documentation.create',
            entity_name='sale_documentation_item',
            entity_id=item.id,
            new_values={'document_type': data.document_type, 'workflow_instance_id': str(workflow_id)},
        )
        return SaleDocumentationService._to_response(
            await SaleDocumentationService._get_item(db, item.id)
        )

    @staticmethod
    async def update(
        db: AsyncSession,
        item_id: UUID,
        data: SaleDocumentationUpdate,
        *,
        user_id: UUID | None,
    ) -> SaleDocumentationItemResponse:
        item = await SaleDocumentationService._get_item(db, item_id)
        if item.status == 'cancelled':
            raise WorkflowRuleViolationError('Documento cancelado não pode ser editado')
        updates = data.model_dump(exclude_unset=True)
        for field, value in updates.items():
            setattr(item, field, value)
        await db.flush()
        await SaleDocumentationService._log_event(db, item, event_type='updated', user_id=user_id)
        return SaleDocumentationService._to_response(item)

    @staticmethod
    async def issue(
        db: AsyncSession,
        item_id: UUID,
        data: SaleDocumentationIssue,
        *,
        user_id: UUID | None,
    ) -> SaleDocumentationItemResponse:
        item = await SaleDocumentationService._get_item(db, item_id)
        if item.status not in {'draft', 'reissued'}:
            raise WorkflowRuleViolationError('Apenas rascunhos podem ser emitidos')
        now = datetime.now(UTC)
        item.status = 'issued'
        item.issued_at = now
        item.issued_by_id = user_id
        if data.reference_number:
            item.reference_number = data.reference_number
        if data.notes:
            item.notes = data.notes
        await db.flush()
        await SaleDocumentationService._log_event(db, item, event_type='issued', user_id=user_id)
        await AuditService.log(
            db,
            user_id=user_id,
            action='sale_documentation.issue',
            entity_name='sale_documentation_item',
            entity_id=item.id,
            new_values={'status': 'issued'},
        )
        return SaleDocumentationService._to_response(item)

    @staticmethod
    async def reissue(
        db: AsyncSession,
        item_id: UUID,
        data: SaleDocumentationReissue,
        *,
        user_id: UUID | None,
    ) -> SaleDocumentationItemResponse:
        item = await SaleDocumentationService._get_item(db, item_id)
        if item.status not in {'issued', 'reissued'}:
            raise WorkflowRuleViolationError('Apenas documentos emitidos podem ser reemitidos')
        item.status = 'reissued'
        item.version += 1
        item.issued_at = datetime.now(UTC)
        item.issued_by_id = user_id
        if data.reference_number:
            item.reference_number = data.reference_number
        if data.notes:
            item.notes = data.notes
        await db.flush()
        await SaleDocumentationService._log_event(db, item, event_type='reissued', user_id=user_id)
        return SaleDocumentationService._to_response(item)

    @staticmethod
    async def attach(
        db: AsyncSession,
        item_id: UUID,
        data: SaleDocumentationAttach,
        *,
        user_id: UUID | None,
    ) -> SaleDocumentationItemResponse:
        item = await SaleDocumentationService._get_item(db, item_id)
        attachment = SaleDocumentationAttachment(
            documentation_item_id=item.id,
            file_name=data.file_name,
            file_path=data.file_path,
            mime_type=data.mime_type,
            file_size=data.file_size,
            version=item.version,
            uploaded_by_id=user_id,
        )
        db.add(attachment)
        await db.flush()
        await SaleDocumentationService._log_event(
            db, item, event_type='attachment_added', user_id=user_id, notes=data.file_name
        )
        await db.refresh(item, attribute_names=['attachments', 'events'])
        return SaleDocumentationService._to_response(item)

    @staticmethod
    async def count_by_status(db: AsyncSession) -> dict[str, int]:
        from sqlalchemy import func as sa_func

        rows = (
            await db.execute(
                select(SaleDocumentationItem.status, sa_func.count()).where(
                    SaleDocumentationItem.deleted_at.is_(None)
                ).group_by(SaleDocumentationItem.status)
            )
        ).all()
        return {status: count for status, count in rows}

    @staticmethod
    async def get_attachment_file(
        db: AsyncSession, attachment_id: UUID
    ) -> tuple[Path, str, str | None]:
        result = await db.execute(
            select(SaleDocumentationAttachment).where(
                SaleDocumentationAttachment.id == attachment_id,
                SaleDocumentationAttachment.deleted_at.is_(None),
            )
        )
        attachment = result.scalar_one_or_none()
        if not attachment:
            raise WorkflowNotFoundError('Anexo não encontrado')
        full_path = Path(settings.upload_dir) / attachment.file_path
        if not full_path.is_file():
            raise WorkflowRuleViolationError('Ficheiro não encontrado no servidor')
        return full_path, attachment.file_name, attachment.mime_type
