"""Invariant evaluation context passed to every check."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any
from uuid import UUID


@dataclass
class InvariantContext:
    """Facts about the intended mutation — never assume ORM objects are present."""

    user_id: UUID | None = None
    lot_id: UUID | None = None
    client_id: UUID | None = None
    contract_id: UUID | None = None
    payment_id: UUID | None = None
    receipt_id: UUID | None = None
    reservation_id: UUID | None = None
    workflow_id: UUID | None = None
    approval_request_id: UUID | None = None
    amount: Decimal | None = None
    exclude_reservation_id: UUID | None = None
    exclude_workflow_id: UUID | None = None
    to_state: str | None = None
    from_state: str | None = None
    extras: dict[str, Any] = field(default_factory=dict)

    def snapshot(self) -> dict[str, Any]:
        data: dict[str, Any] = {}
        for key in (
            'lot_id',
            'client_id',
            'contract_id',
            'payment_id',
            'receipt_id',
            'reservation_id',
            'workflow_id',
            'approval_request_id',
            'to_state',
            'from_state',
        ):
            value = getattr(self, key)
            if value is not None:
                data[key] = str(value)
        if self.amount is not None:
            data['amount'] = str(self.amount)
        if self.extras:
            data['extras'] = {
                k: (str(v) if isinstance(v, UUID) else v) for k, v in self.extras.items()
            }
        return data
