from decimal import Decimal

from pydantic import BaseModel, Field


class ModalityBreakdown(BaseModel):
    modality: str
    count: int
    total_amount: Decimal


class FinanceDashboardResponse(BaseModel):
    total_contracted: Decimal
    total_received: Decimal
    total_outstanding: Decimal
    total_penalties: Decimal
    overdue_installments_count: int
    active_contracts_count: int
    by_modality: list[ModalityBreakdown] = Field(default_factory=list)
