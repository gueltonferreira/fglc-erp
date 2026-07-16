from decimal import Decimal

from pydantic import BaseModel, Field


class DealStateCount(BaseModel):
    state: str
    label: str
    count: int


class DashboardStatsResponse(BaseModel):
    scope: str = Field(
        description="'own' for commercial personal KPIs, 'company' for organisation-wide"
    )
    developments_count: int
    clients_count: int
    lots_total: int
    lots_available: int
    lots_sold: int
    lots_reserved: int
    lots_in_payment: int = 0
    users_count: int
    leads_count: int
    active_deals_count: int
    active_reservations_count: int
    active_contracts_count: int
    total_received: Decimal
    total_pending: Decimal
    deals_by_state: list[DealStateCount]
    pending_services_count: int = 0
    duat_in_progress_count: int = 0
    documentation_issued_count: int = 0
    documentation_pending_count: int = 0
    post_sale_revenue: Decimal = Decimal('0')
