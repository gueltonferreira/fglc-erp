from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.crm import CommercialContact, Lead
from app.modules.crm.schemas.contact import ContactCreate, ContactResponse


class ContactService:
    @staticmethod
    def _active(query):
        return query.where(CommercialContact.deleted_at.is_(None))

    @staticmethod
    def _to_response(contact: CommercialContact) -> ContactResponse:
        return ContactResponse(
            id=contact.id,
            lead_id=contact.lead_id,
            contact_type=contact.contact_type,
            subject=contact.subject,
            notes=contact.notes,
            contacted_at=contact.contacted_at,
            created_by_id=contact.created_by_id,
            created_by_name=contact.created_by.full_name if contact.created_by else None,
            created_at=contact.created_at,
        )

    @staticmethod
    async def list_by_lead(db: AsyncSession, lead_id: UUID):
        query = (
            select(CommercialContact)
            .options(selectinload(CommercialContact.created_by))
            .where(CommercialContact.lead_id == lead_id)
            .order_by(CommercialContact.contacted_at.desc())
        )
        query = ContactService._active(query)
        result = await db.execute(query)
        return [ContactService._to_response(c) for c in result.scalars().all()]

    @staticmethod
    async def create(db: AsyncSession, data: ContactCreate, created_by_id: UUID | None) -> CommercialContact:
        lead = await db.get(Lead, data.lead_id)
        if not lead or lead.deleted_at is not None:
            raise ValueError('Lead não encontrado')
        contact = CommercialContact(**data.model_dump(), created_by_id=created_by_id)
        db.add(contact)
        await db.flush()
        await db.refresh(contact, attribute_names=['created_by'])
        return contact

    @staticmethod
    async def soft_delete(db: AsyncSession, contact: CommercialContact) -> None:
        contact.soft_delete()
        await db.flush()
