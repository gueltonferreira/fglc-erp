from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class LotBase(BaseModel):
    development_id: UUID
    lot_number: str = Field(min_length=1, max_length=50)
    block: str | None = Field(default=None, max_length=50)
    lot_type: str = Field(default='residential', max_length=50)
    width: Decimal | None = Field(default=None, gt=0)
    length: Decimal | None = Field(default=None, gt=0)
    area: Decimal = Field(gt=0)
    price: Decimal = Field(ge=0)
    status: str = Field(default='available', max_length=30)
    registry_number: str | None = Field(default=None, max_length=100)
    coordinates: dict | None = None
    notes: str | None = None


class LotCreate(LotBase):
    pass


class LotUpdate(BaseModel):
    lot_number: str | None = Field(default=None, min_length=1, max_length=50)
    block: str | None = Field(default=None, max_length=50)
    lot_type: str | None = Field(default=None, max_length=50)
    width: Decimal | None = Field(default=None, gt=0)
    length: Decimal | None = Field(default=None, gt=0)
    area: Decimal | None = Field(default=None, gt=0)
    price: Decimal | None = Field(default=None, ge=0)
    status: str | None = Field(default=None, max_length=30)
    registry_number: str | None = Field(default=None, max_length=100)
    coordinates: dict | None = None
    notes: str | None = None


class LotResponse(LotBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    updated_at: datetime
    development_name: str | None = None
    development_code: str | None = None
    has_geometry: bool = False


class LotListResponse(LotResponse):
    pass
