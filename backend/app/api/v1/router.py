from fastapi import APIRouter

from app.api.v1 import audit, auth, clients, dashboard, developments, lots, roles, users
from app.modules.contracts.api.router import router as contracts_router
from app.modules.crm.api.router import crm_router
from app.modules.data_import.api.clients_router import router as clients_import_router
from app.modules.data_import.api.router import router as data_import_lots_router
from app.modules.deals.api.router import router as deals_router
from app.modules.gis.api.router import router as gis_router
from app.modules.finance.api.router import router as finance_router
from app.modules.receipts.api.router import router as receipts_router
from app.modules.reservations.api.router import router as reservations_router
from app.modules.sales.api.router import router as sales_router
from app.modules.documentation.api.router import router as documentation_router
from app.modules.post_sale.api.router import router as post_sale_router
from app.modules.workflow.api.router import workflow_router
from app.modules.approvals.api.router import router as approvals_router
from app.modules.company.api.router import router as company_router
from app.modules.notifications.api.router import router as notifications_router
from app.modules.finance_tasks.api.router import router as finance_tasks_router
from app.modules.development_obligations.api.router import (
    router as development_obligations_router,
)
from app.modules.settlements.api.router import router as settlements_router
from app.modules.identity.api.identity_router import router as identity_router
from app.modules.identity.api.members_router import router as members_router
from app.modules.identity.api.invitations_router import router as invitations_router
from app.modules.identity.api.tenant_auth_router import router as tenant_auth_router
from app.modules.tenant_management.api.migration_prep_router import router as migration_prep_router
from app.modules.domain_tenancy.api.router import router as domain_tenancy_router
from app.modules.commercial_tenancy.api.router import router as commercial_tenancy_router
from app.modules.fglc_activation.api.router import router as fglc_activation_router
from app.modules.commercial_backfill.api.router import router as commercial_backfill_router
from app.platform.api.router import router as platform_router

api_router = APIRouter()
api_router.include_router(platform_router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(roles.router)
api_router.include_router(developments.router)
api_router.include_router(clients.router)
api_router.include_router(lots.router)
api_router.include_router(dashboard.router)
api_router.include_router(audit.router)
api_router.include_router(crm_router)
api_router.include_router(deals_router)
api_router.include_router(sales_router)
api_router.include_router(contracts_router)
api_router.include_router(reservations_router)
api_router.include_router(receipts_router)
api_router.include_router(finance_router)
api_router.include_router(data_import_lots_router)
api_router.include_router(clients_import_router)
api_router.include_router(gis_router)
api_router.include_router(documentation_router)
api_router.include_router(post_sale_router)
api_router.include_router(workflow_router)
api_router.include_router(approvals_router)
api_router.include_router(notifications_router)
api_router.include_router(finance_tasks_router)
api_router.include_router(development_obligations_router)
api_router.include_router(settlements_router)
api_router.include_router(company_router)
api_router.include_router(identity_router)
api_router.include_router(members_router)
api_router.include_router(invitations_router)
api_router.include_router(tenant_auth_router)
api_router.include_router(migration_prep_router)
api_router.include_router(domain_tenancy_router)
api_router.include_router(commercial_tenancy_router)
api_router.include_router(fglc_activation_router)
api_router.include_router(commercial_backfill_router)
