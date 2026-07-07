from fastapi import APIRouter

from app.modules.crm.api import agenda, contacts, follow_ups, leads, reminders

crm_router = APIRouter()
crm_router.include_router(leads.router)
crm_router.include_router(contacts.router)
crm_router.include_router(follow_ups.router)
crm_router.include_router(agenda.router)
crm_router.include_router(reminders.router)
