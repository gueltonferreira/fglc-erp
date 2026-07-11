from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ColumnMapping(BaseModel):
    code: str | None = None
    block: str | None = None
    lot_number: str | None = None
    lot_type: str | None = None
    width: str | None = None
    length: str | None = None
    area: str | None = None
    price: str | None = None
    status: str | None = None
    notes: str | None = None

    def to_dict(self) -> dict[str, str | None]:
        return self.model_dump()


class RawRow(BaseModel):
    row_number: int
    values: dict[str, Any]


class ParseLotsResponse(BaseModel):
    headers: list[str]
    suggested_mapping: ColumnMapping
    total_rows: int
    rows: list[dict[str, Any]]


class ImportRowError(BaseModel):
    row_number: int
    field: str | None = None
    message: str
    code: str | None = None


class ImportRowPreview(BaseModel):
    row_number: int
    code: str | None = None
    block: str | None = None
    lot_number: str | None = None
    lot_type: str | None = None
    width: str | None = None
    length: str | None = None
    area: str | None = None
    price: str | None = None
    status: str | None = None
    notes: str | None = None
    valid: bool = True


class ValidateLotsRequest(BaseModel):
    development_id: UUID
    column_mapping: ColumnMapping
    rows: list[dict[str, Any]]


class ValidateLotsResponse(BaseModel):
    valid: bool
    total_rows: int
    valid_rows: int
    error_count: int
    errors: list[ImportRowError]
    preview: list[ImportRowPreview]


class ImportLotsRequest(BaseModel):
    development_id: UUID
    column_mapping: ColumnMapping
    rows: list[dict[str, Any]]


class ImportLotsReport(BaseModel):
    imported: int = 0
    ignored: int = 0
    duplicated: int = 0
    errors: int = 0
    processing_time_ms: int = 0
    error_details: list[ImportRowError] = Field(default_factory=list)
    duplicated_codes: list[str] = Field(default_factory=list)
    imported_codes: list[str] = Field(default_factory=list)


class ImportLotsResponse(BaseModel):
    report: ImportLotsReport
    development_id: UUID
    development_name: str | None = None
