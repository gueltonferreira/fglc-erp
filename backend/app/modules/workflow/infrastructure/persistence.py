from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.workflow import (
    WorkflowEventLog,
    WorkflowInstance,
    WorkflowTransition,
    WorkflowTransitionDocument,
)
from dataclasses import fields, is_dataclass

from app.modules.workflow.domain.json_payload import json_safe
from app.modules.workflow.domain.value_objects import SubjectReference


class SqlAlchemyWorkflowRepository:
    async def next_reference_number(
        self, db: AsyncSession, *, prefix: str, workflow_type: str
    ) -> str:
        year = datetime.now(UTC).year
        await db.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': int(f'3{year}')})
        full_prefix = f'{prefix}-{year}-'
        regex = f'^{prefix}-{year}-([0-9]+)$'
        max_seq = (
            await db.execute(
                text(
                    """
                    SELECT COALESCE(
                        MAX(CAST(regexp_replace(reference_number, :regex, '\\1') AS INTEGER)),
                        0
                    )
                    FROM workflow_instances
                    WHERE reference_number ~ :regex
                    """
                ),
                {'regex': regex},
            )
        ).scalar_one()
        return f'{full_prefix}{(max_seq + 1):04d}'

    async def get_by_id(self, db: AsyncSession, instance_id: UUID) -> WorkflowInstance | None:
        result = await db.execute(
            select(WorkflowInstance)
            .options(
                selectinload(WorkflowInstance.transitions).selectinload(
                    WorkflowTransition.user
                ),
                selectinload(WorkflowInstance.transitions).selectinload(
                    WorkflowTransition.documents
                ),
                selectinload(WorkflowInstance.owner),
                selectinload(WorkflowInstance.started_by),
            )
            .where(
                WorkflowInstance.id == instance_id,
                WorkflowInstance.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    async def get_by_id_for_update(
        self, db: AsyncSession, instance_id: UUID
    ) -> WorkflowInstance | None:
        result = await db.execute(
            select(WorkflowInstance)
            .where(
                WorkflowInstance.id == instance_id,
                WorkflowInstance.deleted_at.is_(None),
            )
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def get_active_by_subject(
        self,
        db: AsyncSession,
        *,
        workflow_type: str,
        subject: SubjectReference,
        terminal_states: frozenset[str],
    ) -> WorkflowInstance | None:
        result = await db.execute(
            select(WorkflowInstance)
            .where(
                WorkflowInstance.subject_type == subject.subject_type,
                WorkflowInstance.subject_id == subject.subject_id,
                WorkflowInstance.workflow_type.in_([workflow_type, 'sale']),
                WorkflowInstance.deleted_at.is_(None),
                WorkflowInstance.current_state.notin_(terminal_states),
            )
            .order_by(WorkflowInstance.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_latest_by_subject(
        self,
        db: AsyncSession,
        *,
        workflow_type: str,
        subject: SubjectReference,
    ) -> WorkflowInstance | None:
        result = await db.execute(
            select(WorkflowInstance)
            .options(
                selectinload(WorkflowInstance.transitions).selectinload(
                    WorkflowTransition.user
                ),
                selectinload(WorkflowInstance.transitions).selectinload(
                    WorkflowTransition.documents
                ),
            )
            .where(
                WorkflowInstance.subject_type == subject.subject_type,
                WorkflowInstance.subject_id == subject.subject_id,
                WorkflowInstance.workflow_type.in_([workflow_type, 'sale']),
                WorkflowInstance.deleted_at.is_(None),
            )
            .order_by(WorkflowInstance.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def save_instance(
        self, db: AsyncSession, instance: WorkflowInstance
    ) -> WorkflowInstance:
        db.add(instance)
        await db.flush()
        return instance

    async def save_transition(
        self, db: AsyncSession, transition: WorkflowTransition
    ) -> WorkflowTransition:
        db.add(transition)
        await db.flush()
        return transition

    async def attach_documents(
        self, db: AsyncSession, transition_id: UUID, document_ids: list[UUID]
    ) -> None:
        for document_id in document_ids:
            db.add(
                WorkflowTransitionDocument(
                    workflow_transition_id=transition_id,
                    document_id=document_id,
                )
            )
        await db.flush()


class WorkflowAuditAdapter:
    async def log_created(
        self,
        db: AsyncSession,
        *,
        user_id: UUID | None,
        instance_id: UUID,
        workflow_type: str,
        subject: SubjectReference,
        initial_state: str,
    ) -> None:
        from app.models.real_estate import AuditLog

        db.add(
            AuditLog(
                user_id=user_id,
                action='workflow.created',
                entity_name='workflow_instance',
                entity_id=instance_id,
                new_values={
                    'workflow_type': workflow_type,
                    'subject_type': subject.subject_type,
                    'subject_id': str(subject.subject_id),
                    'current_state': initial_state,
                },
            )
        )
        await db.flush()

    async def log_transition(
        self,
        db: AsyncSession,
        *,
        user_id: UUID | None,
        instance_id: UUID,
        transition_id: UUID,
        from_state: str,
        to_state: str,
        observations: str | None,
        payload,
    ) -> None:
        from app.models.real_estate import AuditLog

        location = None
        if payload.location and not payload.location.is_empty():
            location = {
                'latitude': str(payload.location.latitude) if payload.location.latitude else None,
                'longitude': str(payload.location.longitude) if payload.location.longitude else None,
                'label': payload.location.label,
            }

        db.add(
            AuditLog(
                user_id=user_id,
                action='workflow.transition',
                entity_name='workflow_instance',
                entity_id=instance_id,
                old_values={'current_state': from_state, 'transition_id': str(transition_id)},
                new_values={
                    'current_state': to_state,
                    'observations': observations,
                    'document_ids': [str(d) for d in payload.document_ids],
                    'location': location,
                    'metadata': json_safe(payload.metadata) if payload.metadata else None,
                },
            )
        )
        await db.flush()


class WorkflowEventDispatcher:
    """Publicador síncrono com persistência (outbox) — preparado para notificações."""

    async def publish(self, db: AsyncSession, event) -> None:
        db.add(
            WorkflowEventLog(
                event_type=event.event_type,
                aggregate_id=event.aggregate_id,
                aggregate_type=event.aggregate_type,
                payload=self._serialize(event),
                occurred_at=event.occurred_at,
                published_at=datetime.now(UTC),
            )
        )
        await db.flush()

    @staticmethod
    def _serialize(event) -> dict:
        data = {}
        event_fields = fields(event) if is_dataclass(event) else []
        for field in event_fields:
            key = field.name
            if key in ('event_id', 'occurred_at', 'aggregate_id', 'aggregate_type'):
                continue
            data[key] = json_safe(getattr(event, key))
        return data
