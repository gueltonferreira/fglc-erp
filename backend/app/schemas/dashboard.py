from decimal import Decimal

from pydantic import BaseModel


class DealStateCount(BaseModel):
    state: str
    label: str
    count: int


class DashboardStatsResponse(BaseModel):
    developments_count: int
    clients_count: int
    lots_total: int
    lots_available: int
    lots_sold: int
    lots_reserved: int
    users_count: int
    leads_count: int
    active_deals_count: int
    active_reservations_count: int
    active_contracts_count: int
    total_received: Decimal
    total_pending: Decimal
    deals_by_state: list[DealStateCount]
