from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID


@dataclass(frozen=True, slots=True)
class SubjectReference:
    """Referência polimórfica ao aggregate root do processo."""

    subject_type: str
    subject_id: UUID


@dataclass(frozen=True, slots=True)
class GeoLocation:
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    label: str | None = None

    def is_empty(self) -> bool:
        return self.latitude is None and self.longitude is None and not self.label


@dataclass(frozen=True, slots=True)
class TransitionPayload:
    to_state: str
    observations: str | None = None
    document_ids: tuple[UUID, ...] = ()
    location: GeoLocation | None = None
    metadata: dict | None = None
