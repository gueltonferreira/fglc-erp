"""Commercial module adapters — consume platform domain/tenancy (Phase 2.6).

Importable and testable. Not invoked by FGLC commercial routers in this phase.
"""

from app.modules.commercial_tenancy.adapters.client_adapter import ClientCommercialAdapter
from app.modules.commercial_tenancy.adapters.contract_adapter import ContractCommercialAdapter
from app.modules.commercial_tenancy.adapters.development_adapter import DevelopmentCommercialAdapter
from app.modules.commercial_tenancy.adapters.documentation_adapter import DocumentationCommercialAdapter
from app.modules.commercial_tenancy.adapters.finance_adapter import FinanceCommercialAdapter
from app.modules.commercial_tenancy.adapters.lot_adapter import LotCommercialAdapter
from app.modules.commercial_tenancy.adapters.receipt_adapter import ReceiptCommercialAdapter
from app.modules.commercial_tenancy.adapters.reservation_adapter import ReservationCommercialAdapter
from app.modules.commercial_tenancy.adapters.sales_adapter import SalesCommercialAdapter

ADAPTER_REGISTRY: dict[str, type] = {
    "sales": SalesCommercialAdapter,
    "reservations": ReservationCommercialAdapter,
    "receipts": ReceiptCommercialAdapter,
    "finance": FinanceCommercialAdapter,
    "documentation": DocumentationCommercialAdapter,
    "contracts": ContractCommercialAdapter,
    "clients": ClientCommercialAdapter,
    "lots": LotCommercialAdapter,
    "developments": DevelopmentCommercialAdapter,
}

__all__ = [
    "ADAPTER_REGISTRY",
    "SalesCommercialAdapter",
    "ReservationCommercialAdapter",
    "ReceiptCommercialAdapter",
    "FinanceCommercialAdapter",
    "DocumentationCommercialAdapter",
    "ContractCommercialAdapter",
    "ClientCommercialAdapter",
    "LotCommercialAdapter",
    "DevelopmentCommercialAdapter",
]
