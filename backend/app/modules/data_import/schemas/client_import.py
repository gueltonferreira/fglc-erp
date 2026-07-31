from typing import Any

from pydantic import BaseModel, Field


class ClientColumnMapping(BaseModel):
    full_name: str | None = None
    phone: str | None = None
    document_number: str | None = None
    tax_number: str | None = None
    email: str | None = None
    address: str | None = None
    notes: str | None = None

    def to_dict(self) -> dict[str, str | None]:
        return self.model_dump()


class ParseClientsResponse(BaseModel):
    headers: list[str]
    suggested_mapping: ClientColumnMapping
    total_rows: int
    rows: list[dict[str, Any]]


class ClientImportRowError(BaseModel):
    row_number: int
    field: str | None = None
    message: str
    value: str | None = None


class ClientImportRowPreview(BaseModel):
    row_number: int
    full_name: str | None = None
    phone: str | None = None
    document_number: str | None = None
    tax_number: str | None = None
    email: str | None = None
    address: str | None = None
    notes: str | None = None
    valid: bool = True
    duplicate: bool = False
    duplicate_reason: str | None = None


class ValidateClientsRequest(BaseModel):
    column_mapping: ClientColumnMapping
    rows: list[dict[str, Any]]


class ValidateClientsResponse(BaseModel):
    valid: bool
    total_rows: int
    valid_rows: int
    duplicate_rows: int
    error_count: int
    errors: list[ClientImportRowError]
    preview: list[ClientImportRowPreview]


class ImportClientsRequest(BaseModel):
    column_mapping: ClientColumnMapping
    rows: list[dict[str, Any]]


class ImportClientsReport(BaseModel):
    imported: int = 0
    ignored: int = 0
    duplicated: int = 0
    errors: int = 0
    processing_time_ms: int = 0
    error_details: list[ClientImportRowError] = Field(default_factory=list)
    duplicated_values: list[str] = Field(default_factory=list)
    imported_client_numbers: list[str] = Field(default_factory=list)


class ImportClientsResponse(BaseModel):
    report: ImportClientsReport
