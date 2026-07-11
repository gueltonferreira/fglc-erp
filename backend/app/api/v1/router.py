from fastapi import APIRouter

from app.api.v1 import audit, auth, clients, dashboard, developments, lots, roles, users
from app.modules.contracts.api.router import router as contracts_router
from app.modules.crm.api.router import crm_router
from app.modules.data_import.api.router import router as data_import_router
from app.modules.deals.api.router import router as deals_router
from app.modules.gis.api.router import router as gis_router
from app.modules.finance.api.router import router as finance_router
from app.modules.receipts.api.router import router as receipts_router
from app.modules.reservations.api.router import router as reservations_router
from app.modules.sales.api.router import router as sales_router
from app.modules.documentation.api.router import router as documentation_router
from app.modules.post_sale.api.router import router as post_sale_router
from app.modules.workflow.api.router import workflow_router

api_router = APIRouter()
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
api_router.include_router(data_import_router)
api_router.include_router(gis_router)
api_router.include_router(documentation_router)
api_router.include_router(post_sale_router)
api_router.include_router(workflow_router)
