from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.real_estate import AuditLog, Client, Contract, Document, Lot
from app.models.workflow import WorkflowInstance, WorkflowTransition
from app.modules.gis.schemas.gis import (
    GisDossierClient,
    GisDossierContract,
    GisDossierDeal,
    GisDossierDocument,
    GisDossierPayment,
    GisDossierTimelineItem,
    GisLotDossier,
)
from app.modules.workflow.definitions.registry import WorkflowDefinitionRegistry
from app.modules.workflow.definitions.sale_lot import SALE_LOT_DEFINITION


class GisDossierService:
    @staticmethod
    async def get_dossier(db: AsyncSession, lot_id: UUID) -> GisLotDossier:
        lot = await db.get(Lot, lot_id)
        if not lot or lot.deleted_at is not None:
            raise ValueError('Lote não encontrado')

        wf_result = await db.execute(
            select(WorkflowInstance)
            .options(
                selectinload(WorkflowInstance.transitions).selectinload(WorkflowTransition.user)
            )
            .where(
                WorkflowInstance.lot_id == lot_id,
                WorkflowInstance.deleted_at.is_(None),
            )
            .order_by(WorkflowInstance.updated_at.desc())
            .limit(1)
        )
        workflow = wf_result.scalar_one_or_none()

        client = None
        deal = None
        workflow_state = None
        if workflow:
            definition = WorkflowDefinitionRegistry.get(SALE_LOT_DEFINITION.code)
            workflow_state = workflow.current_state
            deal = GisDossierDeal(
                id=workflow.id,
                reference_number=workflow.reference_number,
                current_state=workflow.current_state,
                current_state_label=definition.label_for(workflow.current_state),
            )
            if workflow.client_id:
                c = await db.get(Client, workflow.client_id)
                if c:
                    client = GisDossierClient(
                        id=c.id,
                        full_name=c.full_name,
                        client_number=c.client_number,
                        phone=c.phone,
                        email=c.email,
                    )

        contracts_result = await db.execute(
            select(Contract)
            .options(selectinload(Contract.payments))
            .where(Contract.lot_id == lot_id, Contract.deleted_at.is_(None))
            .order_by(Contract.contract_date.desc())
        )
        contracts = list(contracts_result.scalars().all())

        dossier_contracts = [
            GisDossierContract(
                id=c.id,
                contract_number=c.contract_number,
                status=c.status,
                total_amount=c.total_amount,
                signed_at=c.signed_at,
            )
            for c in contracts
        ]

        payments: list[GisDossierPayment] = []
        for contract in contracts:
            for p in contract.payments:
                if p.deleted_at is None:
                    payments.append(
                        GisDossierPayment(
                            id=p.id,
                            installment_number=p.installment_number,
                            amount_due=p.amount_due,
                            amount_paid=p.amount_paid,
                            status=p.status,
                            due_date=p.due_date.isoformat(),
                        )
                    )

        docs_result = await db.execute(
            select(Document).where(
                Document.lot_id == lot_id,
                Document.deleted_at.is_(None),
                Document.is_active.is_(True),
            )
        )
        documents = [
            GisDossierDocument(
                id=d.id,
                title=d.title,
                document_type=d.document_type,
                created_at=d.created_at,
            )
            for d in docs_result.scalars().all()
        ]

        timeline: list[GisDossierTimelineItem] = []
        if workflow:
            for t in sorted(workflow.transitions, key=lambda x: x.transitioned_at):
                timeline.append(
                    GisDossierTimelineItem(
                        id=t.id,
                        action='workflow.transition',
                        created_at=t.transitioned_at,
                        user_name=t.user.full_name if t.user else None,
                        details={
                            'from_state': t.from_state,
                            'to_state': t.to_state,
                            'observations': t.observations,
                        },
                    )
                )

        audit_result = await db.execute(
            select(AuditLog)
            .where(AuditLog.entity_name == 'lot', AuditLog.entity_id == lot_id)
            .order_by(AuditLog.created_at.desc())
            .limit(20)
        )
        for log in audit_result.scalars().all():
            timeline.append(
                GisDossierTimelineItem(
                    id=log.id,
                    action=log.action,
                    created_at=log.created_at,
                    details=log.new_values,
                )
            )

        timeline.sort(key=lambda x: x.created_at, reverse=True)

        return GisLotDossier(
            lot_id=lot.id,
            code=lot.registry_number,
            lot_number=lot.lot_number,
            block=lot.block,
            area=lot.area,
            status=lot.status,
            notes=lot.notes,
            client=client,
            deal=deal,
            workflow_state=workflow_state,
            payments=payments,
            contracts=dossier_contracts,
            documents=documents,
            timeline=timeline[:50],
        )
