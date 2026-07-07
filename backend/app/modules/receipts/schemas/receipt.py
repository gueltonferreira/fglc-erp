from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


class ReceiptListItem(BaseModel):
    id: UUID
    receipt_number: str
    payment_id: UUID
    issued_by_id: UUID | None
    issued_at: datetime
    amount: Decimal
    status: str
    contract_number: str | None = None
    client_name: str | None = None
    installment_number: int | None = None

    model_config = {'from_attributes': True}


class ReceiptDetailResponse(ReceiptListItem):
    payment_method: str | None = None
    notes: str | None = None
    issued_by_name: str | None = None
