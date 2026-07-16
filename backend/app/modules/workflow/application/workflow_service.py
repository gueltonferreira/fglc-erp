from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.crm import Lead
from app.models.workflow import WorkflowInstance, WorkflowTransition
from app.modules.workflow.definitions.registry import WorkflowDefinitionRegistry
from app.modules.workflow.definitions.sale_lot_states import SALE_LOT_TERMINAL_STATES
from app.modules.workflow.domain.events import (
    WorkflowInstanceCancelled,
    WorkflowInstanceCompleted,
    WorkflowInstanceStarted,
    WorkflowStateChanged,
)
from app.modules.workflow.domain.exceptions import (
    WorkflowConflictError,
    WorkflowNotFoundError,
    WorkflowTerminalError,
)
from app.modules.workflow.domain.json_payload import json_safe
from app.modules.workflow.domain.value_objects import GeoLocation, SubjectReference, TransitionPayload
from app.modules.workflow.infrastructure.persistence import (
    SqlAlchemyWorkflowRepository,
    WorkflowAuditAdapter,
    WorkflowEventDispatcher,
)


@dataclass
class StartWorkflowCommand:
    workflow_type: str
    subject: SubjectReference
    user_id: UUID | None
    context: dict | None = None


@dataclass
class TransitionWorkflowCommand:
    instance_id: UUID
    payload: TransitionPayload
    user_id: UUID | None


class WorkflowApplicationService:
    """
    Camada de aplicação — orquestra casos de uso sem conhecer detalhes de HTTP ou ORM.
    Depende de ports (repository, audit, events) injetados via composição.
    """

    def __init__( 
        self,
        repository: SqlAlchemyWorkflowRepository | None = None,
        audit: WorkflowAuditAdapter | None = None,
        events: WorkflowEventDispatcher | None = None,
    ) -> None:
        self._repository = repository or SqlAlchemyWorkflowRepository()
        self._audit = audit or WorkflowAuditAdapter()
        self._events = events or WorkflowEventDispatcher()

    def _resolve_definition(self, workflow_type: str):
        return WorkflowDefinitionRegistry.get(workflow_type)

    def _resolve_hooks(self, workflow_type: str):
        return WorkflowDefinitionRegistry.get_hooks(workflow_type)

    async def start(
        self, db: AsyncSession, command: StartWorkflowCommand
    ) -> WorkflowInstance:
        definition = self._resolve_definition(command.workflow_type)

        existing = await self._repository.get_active_by_subject(
            db,
            workflow_type=definition.code,
            subject=command.subject,
            terminal_states=frozenset(
                s for s, d in definition.states.items() if d.is_terminal
            ),
        )
        if existing:
            raise WorkflowConflictError(
                f'Já existe um fluxo activo ({existing.reference_number})'
            )

        reference = await self._repository.next_reference_number(
            db, prefix=definition.reference_prefix, workflow_type=definition.code
        )

        instance = WorkflowInstance(
            reference_number=reference,
            workflow_type=definition.code,
            current_state=definition.initial_state,
            subject_type=command.subject.subject_type,
            subject_id=command.subject.subject_id,
            started_by_id=command.user_id,
            context_json=json_safe(command.context) if command.context else None,
            version=1,
        )
        self._apply_sale_context(instance, command.context)
        await self._repository.save_instance(db, instance)

        now = datetime.now().astimezone()
        bootstrap = WorkflowTransition(
            workflow_instance_id=instance.id,
            from_state=definition.initial_state,
            to_state=definition.initial_state,
            user_id=command.user_id,
            transitioned_at=now,
            observations='Início do processo',
        )
        await self._repository.save_transition(db, bootstrap)

        await self._audit.log_created(
            db,
            user_id=command.user_id,
            instance_id=instance.id,
            workflow_type=definition.code,
            subject=command.subject,
            initial_state=definition.initial_state,
        )

        started_event = WorkflowInstanceStarted(
            aggregate_id=instance.id,
            workflow_type=definition.code,
            subject=command.subject,
            initial_state=definition.initial_state,
            started_by_id=command.user_id,
            reference_number=reference,
            occurred_at=now,
        )
        await self._events.publish(db, started_event)

        return instance

    async def transition(
        self, db: AsyncSession, command: TransitionWorkflowCommand
    ) -> WorkflowInstance:
        instance = await self._repository.get_by_id_for_update(db, command.instance_id)
        if not instance:
            raise WorkflowNotFoundError('Instância de workflow não encontrada')

        definition = self._resolve_definition(instance.workflow_type)
        hooks = self._resolve_hooks(instance.workflow_type)
        from_state = instance.current_state
        payload = command.payload

        if definition.is_terminal(from_state):
            raise WorkflowTerminalError(
                f'Processo em estado terminal ({definition.label_for(from_state)})'
            )

        definition.validate_transition(from_state, payload.to_state)

        from app.platform.invariants.compat import run_or_workflow
        from app.platform.invariants.context import InvariantContext
        from app.platform.invariants.engine import InvariantEngine
        from app.platform.invariants.operations import InvariantOperation

        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.SALE_ADVANCE,
                InvariantContext(
                    workflow_id=instance.id,
                    lot_id=instance.lot_id,
                    client_id=instance.client_id,
                    contract_id=instance.contract_id,
                    from_state=from_state,
                    to_state=payload.to_state,
                    user_id=command.user_id,
                ),
            )
        )

        await hooks.run_guards(db, instance, payload)

        now = datetime.now().astimezone()
        transition = WorkflowTransition(
            workflow_instance_id=instance.id,
            from_state=from_state,
            to_state=payload.to_state,
            user_id=command.user_id,
            transitioned_at=now,
            observations=payload.observations,
            location_label=payload.location.label if payload.location else None,
            latitude=payload.location.latitude if payload.location else None,
            longitude=payload.location.longitude if payload.location else None,
            metadata_json=json_safe(payload.metadata) if payload.metadata else None,
        )
        await self._repository.save_transition(db, transition)

        if payload.document_ids:
            await self._repository.attach_documents(
                db, transition.id, list(payload.document_ids)
            )

        instance.current_state = payload.to_state
        instance.version += 1

        await self._repository.save_instance(db, instance)
        await hooks.run_effects(db, instance, payload, from_state=from_state)

        await self._audit.log_transition(
            db,
            user_id=command.user_id,
            instance_id=instance.id,
            transition_id=transition.id,
            from_state=from_state,
            to_state=payload.to_state,
            observations=payload.observations,
            payload=payload,
        )

        changed_event = WorkflowStateChanged(
            aggregate_id=instance.id,
            workflow_type=instance.workflow_type,
            from_state=from_state,
            to_state=payload.to_state,
            transition_id=transition.id,
            user_id=command.user_id,
            observations=payload.observations,
            document_ids=payload.document_ids,
            location=payload.location,
            occurred_at=now,
        )
        await self._events.publish(db, changed_event)

        if definition.is_terminal(payload.to_state):
            if payload.to_state == 'cancelled':
                await self._events.publish(
                    db,
                    WorkflowInstanceCancelled(
                        aggregate_id=instance.id,
                        workflow_type=instance.workflow_type,
                        from_state=from_state,
                        reason=payload.observations,
                        user_id=command.user_id,
                        occurred_at=now,
                    ),
                )
            else:
                await self._events.publish(
                    db,
                    WorkflowInstanceCompleted(
                        aggregate_id=instance.id,
                        workflow_type=instance.workflow_type,
                        final_state=payload.to_state,
                        occurred_at=now,
                    ),
                )

        return instance

    async def get_allowed_transitions(
        self, db: AsyncSession, instance_id: UUID
    ) -> list[dict]:
        instance = await self._repository.get_by_id(db, instance_id)
        if not instance:
            raise WorkflowNotFoundError('Instância de workflow não encontrada')

        definition = self._resolve_definition(instance.workflow_type)
        if definition.is_terminal(instance.current_state):
            return []

        from app.modules.workflow.definitions.sale_lot_states import SALE_LOT_FINANCIAL_STATES

        return [
            {
                'state': state,
                'label': definition.label_for(state),
                'requires_financial_permission': state in SALE_LOT_FINANCIAL_STATES,
            }
            for state in definition.allowed_targets(instance.current_state)
        ]

    @staticmethod
    def _context_uuid(context: dict, key: str) -> UUID | None:
        value = context.get(key)
        if value is None:
            return None
        if isinstance(value, UUID):
            return value
        return UUID(str(value))

    @staticmethod
    def _apply_sale_context(instance: WorkflowInstance, context: dict | None) -> None:
        if not context:
            return
        instance.lead_id = WorkflowApplicationService._context_uuid(context, 'lead_id')
        instance.client_id = WorkflowApplicationService._context_uuid(context, 'client_id')
        instance.lot_id = WorkflowApplicationService._context_uuid(context, 'lot_id')
        instance.development_id = WorkflowApplicationService._context_uuid(
            context, 'development_id'
        )
        instance.owner_id = WorkflowApplicationService._context_uuid(context, 'owner_id')

    async def start_sale_for_lead(
        self,
        db: AsyncSession,
        lead: Lead,
        user_id: UUID | None,
        lot_id: UUID | None = None,
    ) -> WorkflowInstance:
        return await self.start(
            db,
            StartWorkflowCommand(
                workflow_type='sale_lot',
                subject=SubjectReference(subject_type='lead', subject_id=lead.id),
                user_id=user_id,
                context={
                    'lead_id': lead.id,
                    'client_id': lead.client_id,
                    'lot_id': lot_id,
                    'development_id': lead.development_id,
                    'owner_id': lead.owner_id or user_id,
                },
            ),
        )

    async def ensure_sale_for_lead(
        self, db: AsyncSession, lead: Lead, user_id: UUID | None
    ) -> WorkflowInstance:
        subject = SubjectReference(subject_type='lead', subject_id=lead.id)
        existing = await self._repository.get_active_by_subject(
            db,
            workflow_type='sale_lot',
            subject=subject,
            terminal_states=SALE_LOT_TERMINAL_STATES,
        )
        if existing:
            return existing
        return await self.start_sale_for_lead(db, lead, user_id)

    async def build_transition_payload(
        self,
        *,
        to_state: str,
        observations: str | None = None,
        document_ids: list[UUID] | None = None,
        latitude: Decimal | None = None,
        longitude: Decimal | None = None,
        location_label: str | None = None,
        metadata: dict | None = None,
    ) -> TransitionPayload:
        location = None
        if latitude is not None or longitude is not None or location_label:
            location = GeoLocation(
                latitude=latitude,
                longitude=longitude,
                label=location_label,
            )
        return TransitionPayload(
            to_state=to_state,
            observations=observations,
            document_ids=tuple(document_ids or ()),
            location=location,
            metadata=metadata,
        )
