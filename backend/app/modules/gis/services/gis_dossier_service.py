from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.crm import Lead
from app.models.real_estate import AuditLog, Client, Contract, Development, Document, Lot, Reservation
from app.models.workflow import WorkflowInstance, WorkflowTransition
from app.modules.gis.schemas.gis import (
    GisDossierBalance,
    GisDossierClient,
    GisDossierContract,
    GisDossierDeal,
    GisDossierDocument,
    GisDossierLead,
    GisDossierLocation,
    GisDossierPayment,
    GisDossierReservation,
    GisDossierTimelineItem,
    GisLotDossier,
)
from app.modules.gis.services.geometry import parse_stored_coordinates, parse_utm_zone, utm_to_wgs84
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
        lead = None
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
            if workflow.lead_id:
                lead = await GisDossierService._lead_from_id(db, workflow.lead_id)

        reservation_result = await db.execute(
            select(Reservation)
            .options(selectinload(Reservation.client))
            .where(
                Reservation.lot_id == lot_id,
                Reservation.deleted_at.is_(None),
            )
            .order_by(Reservation.created_at.desc())
            .limit(1)
        )
        reservation_row = reservation_result.scalar_one_or_none()
        reservation = None
        if reservation_row:
            reservation = GisDossierReservation(
                id=reservation_row.id,
                reservation_number=reservation_row.reservation_number,
                status=reservation_row.status,
                valid_until=(
                    reservation_row.valid_until.isoformat()
                    if reservation_row.valid_until
                    else None
                ),
                client_name=(
                    reservation_row.client.full_name if reservation_row.client else None
                ),
            )
            if not lead and reservation_row.lead_id:
                lead = await GisDossierService._lead_from_id(db, reservation_row.lead_id)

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
        total_due = Decimal('0')
        total_paid = Decimal('0')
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
                    total_due += p.amount_due
                    total_paid += p.amount_paid

        balance = None
        if payments:
            outstanding = max(Decimal('0'), total_due - total_paid)
            balance = GisDossierBalance(
                total_due=total_due,
                total_paid=total_paid,
                outstanding=outstanding,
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

        development = await db.get(Development, lot.development_id)
        location = GisDossierService._build_location(lot, development)

        return GisLotDossier(
            lot_id=lot.id,
            code=lot.registry_number,
            lot_number=lot.lot_number,
            block=lot.block,
            width=lot.width,
            length=lot.length,
            area=lot.area,
            price=lot.price,
            status=lot.status,
            notes=lot.notes,
            development_id=lot.development_id,
            development_name=development.name if development else None,
            client=client,
            lead=lead,
            reservation=reservation,
            balance=balance,
            location=location,
            deal=deal,
            workflow_state=workflow_state,
            payments=payments,
            contracts=dossier_contracts,
            documents=documents,
            timeline=timeline[:50],
        )

    @staticmethod
    async def _lead_from_id(db: AsyncSession, lead_id: UUID) -> GisDossierLead | None:
        lead_row = await db.get(Lead, lead_id)
        if not lead_row or lead_row.deleted_at is not None:
            return None
        return GisDossierLead(
            id=lead_row.id,
            lead_number=lead_row.lead_number,
            full_name=lead_row.full_name,
            phone=lead_row.phone,
            email=lead_row.email,
            status=lead_row.status,
        )

    @staticmethod
    def _build_location(lot: Lot, development: Development | None) -> GisDossierLocation | None:
        geom = parse_stored_coordinates(lot.coordinates)
        if not geom and not development:
            return None

        crs = None
        if lot.coordinates and isinstance(lot.coordinates, dict):
            crs = lot.coordinates.get('crs')
        if not crs and development and development.gis_config:
            crs = development.gis_config.get('crs')

        utm_e = utm_n = None
        latitude = longitude = None
        if geom and geom.get('centroid'):
            utm_e, utm_n = geom['centroid'][0], geom['centroid'][1]
            if lot.coordinates and isinstance(lot.coordinates, dict):
                gps = lot.coordinates.get('gps') or lot.coordinates.get('wgs84')
                if isinstance(gps, dict):
                    latitude = gps.get('latitude') or gps.get('lat')
                    longitude = gps.get('longitude') or gps.get('lng') or gps.get('lon')
                elif isinstance(gps, (list, tuple)) and len(gps) >= 2:
                    latitude, longitude = float(gps[0]), float(gps[1])
            if latitude is None and utm_e is not None and utm_n is not None:
                zone, southern = parse_utm_zone(development.gis_config if development else None)
                latitude, longitude = utm_to_wgs84(utm_e, utm_n, zone=zone, southern=southern)

        label_parts = []
        if development:
            if development.city:
                label_parts.append(development.city)
            if development.province:
                label_parts.append(development.province)
        if lot.block:
            label_parts.append(f'Quadra {lot.block}')
        label_parts.append(f'Lote {lot.lot_number}')

        if utm_e is None and utm_n is None and not label_parts:
            return None

        return GisDossierLocation(
            utm_easting=utm_e,
            utm_northing=utm_n,
            crs=crs or 'EPSG:32737',
            latitude=latitude,
            longitude=longitude,
            label=', '.join(label_parts) if label_parts else None,
        )
