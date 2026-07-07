from fastapi import APIRouter

from app.modules.workflow.api import instances, sales

workflow_router = APIRouter()
workflow_router.include_router(instances.router)
workflow_router.include_router(sales.router)
