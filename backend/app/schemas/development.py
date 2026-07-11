from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DevelopmentBase(BaseModel):
    code: str = Field(min_length=2, max_length=50)
    name: str = Field(min_length=2, max_length=255)
    description: str | None = None
    address: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=120)
    province: str | None = Field(default=None, max_length=120)
    country: str = Field(default='Moçambique', max_length=120)
    total_area: Decimal | None = Field(default=None, ge=0)
    status: str = Field(default='planning', max_length=30)
    start_date: date | None = None
    expected_end_date: date | None = None
    is_active: bool = True


class DevelopmentCreate(DevelopmentBase):
    pass


class DevelopmentUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=2, max_length=50)
    name: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = None
    address: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=120)
    province: str | None = Field(default=None, max_length=120)
    country: str | None = Field(default=None, max_length=120)
    total_area: Decimal | None = Field(default=None, ge=0)
    status: str | None = Field(default=None, max_length=30)
    start_date: date | None = None
    expected_end_date: date | None = None
    is_active: bool | None = None


class DevelopmentResponse(DevelopmentBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    updated_at: datetime
    lots_count: int = 0
