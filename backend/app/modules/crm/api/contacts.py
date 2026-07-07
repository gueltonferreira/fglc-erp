from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.crm.schemas.contact import ContactCreate, ContactResponse
from app.modules.crm.services.contact_service import ContactService

router = APIRouter(prefix='/crm/contacts', tags=['CRM — Contactos'])


@router.get('/lead/{lead_id}', response_model=list[ContactResponse])
async def list_contacts_by_lead(
    lead_id: UUID,
    _auth=Depends(require_permission(PermissionCode.CRM_CONTACTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    return await ContactService.list_by_lead(db, lead_id)


@router.post('', response_model=ContactResponse, status_code=status.HTTP_201_CREATED)
async def create_contact(
    payload: ContactCreate,
    auth=Depends(require_permission(PermissionCode.CRM_CONTACTS_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        contact = await ContactService.create(db, payload, created_by_id=auth.user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return ContactService._to_response(contact)
