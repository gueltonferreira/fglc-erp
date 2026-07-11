from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class SaleDocumentationAttachmentResponse(BaseModel):
    id: UUID
    file_name: str
    file_path: str
    mime_type: str | None
    file_size: int | None
    version: int
    uploaded_by_id: UUID | None
    created_at: datetime

    model_config = {'from_attributes': True}


class SaleDocumentationEventResponse(BaseModel):
    id: UUID
    event_type: str
    user_id: UUID | None
    notes: str | None
    metadata_json: dict | None
    created_at: datetime

    model_config = {'from_attributes': True}


class SaleDocumentationItemResponse(BaseModel):
    id: UUID
    workflow_instance_id: UUID
    contract_id: UUID | None
    document_type: str
    document_type_label: str
    status: str
    status_label: str
    reference_number: str | None
    version: int
    issued_at: datetime | None
    issued_by_id: UUID | None
    responsible_id: UUID | None
    notes: str | None
    metadata_json: dict | None
    created_at: datetime
    updated_at: datetime
    attachments: list[SaleDocumentationAttachmentResponse] = Field(default_factory=list)
    events: list[SaleDocumentationEventResponse] = Field(default_factory=list)


class SaleDocumentationCreate(BaseModel):
    document_type: str
    notes: str | None = None
    responsible_id: UUID | None = None
    metadata_json: dict | None = None


class SaleDocumentationUpdate(BaseModel):
    notes: str | None = None
    responsible_id: UUID | None = None
    metadata_json: dict | None = None


class SaleDocumentationIssue(BaseModel):
    reference_number: str | None = None
    notes: str | None = None


class SaleDocumentationReissue(BaseModel):
    notes: str | None = None
    reference_number: str | None = None


class SaleDocumentationAttach(BaseModel):
    file_name: str
    file_path: str
    mime_type: str | None = None
    file_size: int | None = None
