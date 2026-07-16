from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit_service import AuditService
from app.models.crm import Lead
from app.models.real_estate import Client, Development, Lot
from app.services.lot_allocation_service import LotAllocationService
from app.services.lot_service import LotService
from app.models.workflow import WorkflowInstance, WorkflowTransition
from app.modules.workflow.domain.sale_lot_policy import SaleLotPolicy
from app.modules.workflow.application.workflow_service import (
    StartWorkflowCommand,
    TransitionWorkflowCommand,
    WorkflowApplicationService,
)
from app.modules.workflow.definitions.registry import WorkflowDefinitionRegistry
from app.modules.workflow.definitions.sale_lot_states import (
    SALE_LOT_FINANCIAL_STATES,
    SALE_LOT_TERMINAL_STATES,
    SaleLotState,
)
from app.modules.workflow.integrations.sale_lot import LEAD_STATUS_TO_WORKFLOW
from app.modules.workflow.domain.exceptions import (
    WorkflowConflictError,
    WorkflowNotFoundError,
    WorkflowRuleViolationError,
)
from app.modules.workflow.domain.value_objects import SubjectReference
from app.modules.workflow.infrastructure.persistence import SqlAlchemyWorkflowRepository
from app.modules.workflow.schemas.workflow import (
    AllowedTransition,
    AllowedTransitionsResponse,
    WorkflowAdvanceRequest,
    WorkflowAvailableLotItem,
    WorkflowAvailableLotsResponse,
    WorkflowInstanceResponse,
    WorkflowTransitionResponse,
)

_app_service = WorkflowApplicationService()
_repository = SqlAlchemyWorkflowRepository()


class SaleWorkflowService:
    @staticmethod
    async def _lot_ids_in_active_workflows(
        db: AsyncSession, *, exclude_instance_id: UUID | None = None
    ) -> set[UUID]:
        return await SaleLotPolicy.lot_ids_in_active_workflows(
            db, exclude_instance_id=exclude_instance_id
        )

    @staticmethod
    async def _assert_lot_linkable(
        db: AsyncSession,
        lot: Lot,
        *,
        instance_id: UUID | None = None,
        current_lot_id: UUID | None = None,
    ) -> None:
        await SaleLotPolicy.assert_linkable(
            db,
            lot,
            instance_id=instance_id,
            current_lot_id=current_lot_id,
        )

    @staticmethod
    def _transition_to_response(t: WorkflowTransition) -> WorkflowTransitionResponse:
        return WorkflowTransitionResponse(
            id=t.id,
            from_state=t.from_state,
            to_state=t.to_state,
            user_id=t.user_id,
            user_name=t.user.full_name if t.user else None,
            transitioned_at=t.transitioned_at,
            observations=t.observations,
            location_label=t.location_label,
            latitude=t.latitude,
            longitude=t.longitude,
            document_ids=[d.document_id for d in t.documents],
            metadata_json=t.metadata_json,
        )

    @staticmethod
    async def _to_response(instance: WorkflowInstance) -> WorkflowInstanceResponse:
        definition = WorkflowDefinitionRegistry.get(instance.workflow_type)
        owner_name = instance.owner.full_name if instance.owner else None
        transitions = [
            SaleWorkflowService._transition_to_response(t) for t in instance.transitions
        ]
        return WorkflowInstanceResponse(
            id=instance.id,
            reference_number=instance.reference_number,
            workflow_type=instance.workflow_type,
            workflow_name=definition.name,
            current_state=instance.current_state,
            current_state_label=definition.label_for(instance.current_state),
            subject_type=instance.subject_type,
            subject_id=instance.subject_id,
            lead_id=instance.lead_id,
            client_id=instance.client_id,
            lot_id=instance.lot_id,
            development_id=instance.development_id,
            owner_id=instance.owner_id,
            owner_name=owner_name,
            started_by_id=instance.started_by_id,
            version=instance.version,
            completed_at=instance.completed_at,
            cancelled_at=instance.cancelled_at,
            cancelled_reason=instance.cancelled_reason,
            created_at=instance.created_at,
            updated_at=instance.updated_at,
            transitions=transitions,
        )

    @staticmethod
    async def start(
        db: AsyncSession,
        *,
        lead_id: UUID,
        user_id: UUID | None,
        lot_id: UUID | None = None,
    ) -> WorkflowInstanceResponse:
        lead = await db.get(Lead, lead_id)
        if not lead or lead.deleted_at is not None:
            raise WorkflowNotFoundError('Lead não encontrado')
        if lot_id:
            lot = await db.get(Lot, lot_id)
            if not lot:
                raise WorkflowNotFoundError('Lote não encontrado')
            await SaleWorkflowService._assert_lot_linkable(db, lot)
        instance = await _app_service.start_sale_for_lead(db, lead, user_id, lot_id)
        full = await _repository.get_by_id(db, instance.id)
        return await SaleWorkflowService._to_response(full)  # type: ignore[arg-type]

    @staticmethod
    async def get_by_id(db: AsyncSession, instance_id: UUID) -> WorkflowInstanceResponse:
        instance = await _repository.get_by_id(db, instance_id)
        if not instance:
            raise WorkflowNotFoundError('Fluxo não encontrado')
        return await SaleWorkflowService._to_response(instance)

    @staticmethod
    async def get_latest_by_lead(db: AsyncSession, lead_id: UUID) -> WorkflowInstanceResponse | None:
        subject = SubjectReference(subject_type='lead', subject_id=lead_id)
        instance = await _repository.get_latest_by_subject(
            db, workflow_type='sale_lot', subject=subject
        )
        if not instance:
            return None
        return await SaleWorkflowService._to_response(instance)

    @staticmethod
    async def link_entities(
        db: AsyncSession,
        instance_id: UUID,
        *,
        client_id: UUID | None = None,
        lot_id: UUID | None = None,
        development_id: UUID | None = None,
        user_id: UUID | None = None,
    ) -> WorkflowInstanceResponse:
        instance = await _repository.get_by_id(db, instance_id)
        if not instance:
            raise WorkflowNotFoundError('Fluxo não encontrado')
        if client_id is not None:
            client = await db.get(Client, client_id)
            if not client or client.deleted_at is not None:
                raise WorkflowNotFoundError('Cliente não encontrado')
            instance.client_id = client_id
        if lot_id is not None:
            lot = await LotAllocationService.lock_lot(db, lot_id)
            await SaleWorkflowService._assert_lot_linkable(
                db,
                lot,
                instance_id=instance.id,
                current_lot_id=instance.lot_id,
            )
            instance.lot_id = lot_id
            instance.development_id = lot.development_id
        if development_id is not None:
            dev = await db.get(Development, development_id)
            if not dev or dev.deleted_at is not None:
                raise WorkflowNotFoundError('Empreendimento não encontrado')
            instance.development_id = development_id
        await db.flush()
        await AuditService.log(
            db,
            user_id=user_id,
            action='workflow.sale.link',
            entity_name='workflow_instance',
            entity_id=instance.id,
            new_values={
                'client_id': str(client_id) if client_id else None,
                'lot_id': str(lot_id) if lot_id else None,
                'development_id': str(development_id) if development_id else None,
            },
        )
        return await SaleWorkflowService._to_response(instance)

    @staticmethod
    async def transition(
        db: AsyncSession,
        instance_id: UUID,
        *,
        to_state: str,
        user_id: UUID | None,
        observations: str | None = None,
        document_ids: list[UUID] | None = None,
        latitude: Decimal | None = None,
        longitude: Decimal | None = None,
        location_label: str | None = None,
        metadata: dict | None = None,
    ) -> WorkflowInstanceResponse:
        payload = await _app_service.build_transition_payload(
            to_state=to_state,
            observations=observations,
            document_ids=document_ids,
            latitude=latitude,
            longitude=longitude,
            location_label=location_label,
            metadata=metadata,
        )
        instance = await _app_service.transition(
            db,
            TransitionWorkflowCommand(
                instance_id=instance_id,
                payload=payload,
                user_id=user_id,
            ),
        )
        full = await _repository.get_by_id(db, instance.id)
        return await SaleWorkflowService._to_response(full)  # type: ignore[arg-type]

    @staticmethod
    def _lot_to_available_item(lot: Lot) -> WorkflowAvailableLotItem:
        return WorkflowAvailableLotItem(
            id=lot.id,
            development_id=lot.development_id,
            lot_number=lot.lot_number,
            block=lot.block,
            lot_type=lot.lot_type,
            width=lot.width,
            length=lot.length,
            area=lot.area,
            price=lot.price,
            status=lot.status,
            registry_number=lot.registry_number,
            development_name=lot.development.name if lot.development else None,
            development_code=lot.development.code if lot.development else None,
        )

    @staticmethod
    async def list_available_lots(
        db: AsyncSession,
        instance_id: UUID,
        *,
        search: str | None = None,
        limit: int = 20,
    ) -> WorkflowAvailableLotsResponse:
        instance = await _repository.get_by_id(db, instance_id)
        if not instance:
            raise WorkflowNotFoundError('Fluxo não encontrado')

        development_id = instance.development_id
        development_name: str | None = None

        if not development_id and instance.lead_id:
            lead = await db.get(Lead, instance.lead_id)
            if lead and lead.deleted_at is None:
                development_id = lead.development_id

        if development_id:
            dev = await db.get(Development, development_id)
            development_name = dev.name if dev else None

        normalized_search = search.strip() if search else None
        if normalized_search is not None and len(normalized_search) < 2:
            return WorkflowAvailableLotsResponse(
                items=[],
                total=0,
                development_id=development_id,
                development_name=development_name,
                fallback_all_developments=False,
            )

        page_limit = min(max(limit, 1), 20) if normalized_search else 200

        blocked = await SaleWorkflowService._lot_ids_in_active_workflows(
            db, exclude_instance_id=instance_id
        )
        items, _total = await LotService.list(
            db,
            development_id=development_id,
            status='available',
            search=normalized_search,
            limit=page_limit,
        )
        selectable = [lot for lot in items if lot.id not in blocked]

        if not normalized_search and instance.lot_id and instance.lot_id not in {lot.id for lot in selectable}:
            linked_lot = await LotService.get_by_id(db, instance.lot_id)
            if linked_lot and linked_lot.status == 'available':
                selectable = [linked_lot, *selectable]

        if normalized_search:
            selectable = selectable[:page_limit]

        return WorkflowAvailableLotsResponse(
            items=[SaleWorkflowService._lot_to_available_item(lot) for lot in selectable],
            total=len(selectable),
            development_id=development_id,
            development_name=development_name,
            fallback_all_developments=False,
        )

    @staticmethod
    async def get_allowed_transitions(
        db: AsyncSession, instance_id: UUID
    ) -> AllowedTransitionsResponse:
        instance = await _repository.get_by_id(db, instance_id)
        if not instance:
            raise WorkflowNotFoundError('Fluxo não encontrado')
        definition = WorkflowDefinitionRegistry.get(instance.workflow_type)
        allowed = await _app_service.get_allowed_transitions(db, instance_id)
        return AllowedTransitionsResponse(
            current_state=instance.current_state,
            current_state_label=definition.label_for(instance.current_state),
            allowed=[AllowedTransition(**item) for item in allowed],
        )

    @staticmethod
    async def ensure_for_lead(db: AsyncSession, lead: Lead, user_id: UUID | None) -> WorkflowInstance:
        return await _app_service.ensure_sale_for_lead(db, lead, user_id)

    @staticmethod
    async def reserve_from_lot(
        db: AsyncSession,
        *,
        lot_id: UUID,
        user_id: UUID,
        user_permissions: set[str],
        client_id: UUID | None = None,
        full_name: str | None = None,
        email: str | None = None,
        phone: str | None = None,
        notes: str | None = None,
    ) -> WorkflowInstanceResponse:
        """Cria lead/cliente, liga o lote e avança até Reserva."""
        from app.modules.crm.schemas.lead import LeadCreate
        from app.modules.crm.services.lead_service import LeadService
        from app.modules.workflow.services.sale_workflow_engine import SaleWorkflowEngine
        from app.platform.invariants.compat import run_or_workflow
        from app.platform.invariants.context import InvariantContext
        from app.platform.invariants.engine import InvariantEngine
        from app.platform.invariants.operations import InvariantOperation

        lot = await LotAllocationService.lock_lot(db, lot_id)
        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.SALE_START,
                InvariantContext(lot_id=lot_id, client_id=client_id, user_id=user_id),
            )
        )
        await SaleWorkflowService._assert_lot_linkable(db, lot)

        if client_id:
            client = await db.get(Client, client_id)
            if not client or client.deleted_at is not None:
                raise WorkflowNotFoundError('Cliente não encontrado')
            lead = await LeadService.create(
                db,
                LeadCreate(
                    full_name=full_name or client.full_name,
                    email=email or client.email,
                    phone=phone or client.phone,
                    origin='walk_in',
                    development_id=lot.development_id,
                    owner_id=user_id,
                    notes=notes,
                    client_id=client.id,
                ),
                owner_id=user_id,
                user_id=user_id,
            )
        else:
            if not full_name:
                raise WorkflowRuleViolationError('Nome do cliente é obrigatório')
            lead = await LeadService.create(
                db,
                LeadCreate(
                    full_name=full_name,
                    email=email,
                    phone=phone,
                    origin='walk_in',
                    development_id=lot.development_id,
                    owner_id=user_id,
                    notes=notes,
                ),
                owner_id=user_id,
                user_id=user_id,
            )

        wf = await SaleWorkflowService.get_latest_by_lead(db, lead.id)
        if not wf:
            raise WorkflowNotFoundError('Workflow não criado para o lead')

        await SaleWorkflowService.link_entities(
            db, wf.id, lot_id=lot.id, client_id=lead.client_id, user_id=user_id
        )

        # Avança visitas comerciais até Qualificado, depois Reserva
        commercial_targets = (
            SaleLotState.VISIT_SCHEDULED,
            SaleLotState.VISIT_COMPLETED,
            SaleLotState.QUALIFIED,
            SaleLotState.RESERVATION,
        )
        for _ in commercial_targets:
            instance = await _repository.get_by_id(db, wf.id)
            if not instance:
                raise WorkflowNotFoundError('Fluxo não encontrado')
            if instance.current_state == SaleLotState.RESERVATION:
                break
            if instance.current_state not in {
                SaleLotState.LEAD,
                SaleLotState.VISIT_SCHEDULED,
                SaleLotState.VISIT_COMPLETED,
                SaleLotState.QUALIFIED,
            }:
                break
            await SaleWorkflowEngine.advance(
                db,
                instance.id,
                WorkflowAdvanceRequest(
                    expected_state=instance.current_state,
                    lot_id=lot.id if instance.current_state == SaleLotState.QUALIFIED else None,
                    observations=notes,
                ),
                user_id=user_id,
                user_permissions=user_permissions,
            )

        return await SaleWorkflowService.get_by_id(db, wf.id)

    @staticmethod
    async def sync_from_lead_status(
        db: AsyncSession,
        lead: Lead,
        new_status: str,
        user_id: UUID | None,
        *,
        lost_reason: str | None = None,
    ) -> WorkflowInstance | None:
        workflow_state = LEAD_STATUS_TO_WORKFLOW.get(new_status)
        if not workflow_state:
            return None
        instance = await _app_service.ensure_sale_for_lead(db, lead, user_id)
        if instance.current_state == workflow_state:
            return instance
        from app.modules.workflow.definitions.sale_lot_states import next_state

        expected_next = next_state(instance.current_state)
        if workflow_state != expected_next and workflow_state != SaleLotState.CANCELLED:
            raise WorkflowRuleViolationError(
                'O estado do lead não pode saltar etapas do fluxo. Use a página do negócio.'
            )
        payload = await _app_service.build_transition_payload(
            to_state=workflow_state,
            observations=lost_reason if workflow_state == 'cancelled' else None,
        )
        return await _app_service.transition(
            db,
            TransitionWorkflowCommand(
                instance_id=instance.id,
                payload=payload,
                user_id=user_id,
            ),
        )

    @staticmethod
    async def link_client_on_convert(db: AsyncSession, lead: Lead) -> None:
        subject = SubjectReference(subject_type='lead', subject_id=lead.id)
        instance = await _repository.get_active_by_subject(
            db,
            workflow_type='sale_lot',
            subject=subject,
            terminal_states=SALE_LOT_TERMINAL_STATES,
        )
        if instance and lead.client_id:
            instance.client_id = lead.client_id
            await db.flush()

    @staticmethod
    def requires_financial_permission(to_state: str) -> bool:
        return to_state in SALE_LOT_FINANCIAL_STATES


class WorkflowQueryService:
    """Consultas genéricas sobre instâncias de workflow."""

    @staticmethod
    async def get_definition(workflow_type: str) -> dict:
        definition = WorkflowDefinitionRegistry.get(workflow_type)
        return {
            'code': definition.code,
            'name': definition.name,
            'version': definition.version,
            'initial_state': definition.initial_state,
            'states': [
                {'code': s.code, 'label': s.label, 'is_terminal': s.is_terminal}
                for s in definition.states.values()
            ],
        }

    @staticmethod
    async def start_generic(
        db: AsyncSession,
        *,
        workflow_type: str,
        subject_type: str,
        subject_id: UUID,
        user_id: UUID | None,
        context: dict | None = None,
    ) -> WorkflowInstanceResponse:
        instance = await _app_service.start(
            db,
            StartWorkflowCommand(
                workflow_type=workflow_type,
                subject=SubjectReference(subject_type=subject_type, subject_id=subject_id),
                user_id=user_id,
                context=context,
            ),
        )
        full = await _repository.get_by_id(db, instance.id)
        return await SaleWorkflowService._to_response(full)  # type: ignore[arg-type]
