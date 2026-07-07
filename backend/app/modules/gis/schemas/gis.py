from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class GisPoint(BaseModel):
    x: float
    y: float


class GisPolygon(BaseModel):
    type: str = 'Polygon'
    coordinates: list[list[list[float]]]


class GisLotObject(BaseModel):
    id: UUID
    code: str | None = None
    lot_number: str
    block: str | None = None
    polygon: GisPolygon | None = None
    centroid: list[float] | None = None
    area: Decimal
    status: str
    deal_id: UUID | None = None
    client_id: UUID | None = None
    workflow_id: UUID | None = None
    client_name: str | None = None
    price: Decimal | None = None
    has_geometry: bool = False


class GisStatusThemeItem(BaseModel):
    status: str
    label: str
    stroke: str
    fill: str
    fill_opacity: str = Field(alias='fillOpacity')

    model_config = {'populate_by_name': True}


class GisMapBounds(BaseModel):
    min_x: float
    min_y: float
    max_x: float
    max_y: float


class GisLayerState(BaseModel):
    id: str
    label: str
    visible: bool = True


class GisMapResponse(BaseModel):
    development_id: UUID
    development_name: str
    development_code: str
    lots: list[GisLotObject]
    bounds: GisMapBounds | None = None
    theme: list[GisStatusThemeItem]
    layers: list[GisLayerState]
    lots_with_geometry: int
    lots_total: int


class GisSearchRequest(BaseModel):
    development_id: UUID
    code: str | None = None
    client: str | None = None
    block: str | None = None
    status: str | None = None


class GisSearchResponse(BaseModel):
    items: list[GisLotObject]
    total: int


class GisDossierClient(BaseModel):
    id: UUID
    full_name: str
    client_number: str | None = None
    phone: str | None = None
    email: str | None = None


class GisDossierDeal(BaseModel):
    id: UUID
    reference_number: str
    current_state: str
    current_state_label: str | None = None


class GisDossierPayment(BaseModel):
    id: UUID
    installment_number: int | None
    amount_due: Decimal
    amount_paid: Decimal
    status: str
    due_date: str


class GisDossierContract(BaseModel):
    id: UUID
    contract_number: str
    status: str
    total_amount: Decimal
    signed_at: datetime | None = None


class GisDossierDocument(BaseModel):
    id: UUID
    title: str
    document_type: str
    created_at: datetime


class GisDossierTimelineItem(BaseModel):
    id: UUID
    action: str
    created_at: datetime
    user_name: str | None = None
    details: dict | None = None


class GisLotDossier(BaseModel):
    lot_id: UUID
    code: str | None
    lot_number: str
    block: str | None
    area: Decimal
    status: str
    notes: str | None
    client: GisDossierClient | None = None
    deal: GisDossierDeal | None = None
    workflow_state: str | None = None
    payments: list[GisDossierPayment] = Field(default_factory=list)
    contracts: list[GisDossierContract] = Field(default_factory=list)
    documents: list[GisDossierDocument] = Field(default_factory=list)
    timeline: list[GisDossierTimelineItem] = Field(default_factory=list)


class GisGeoJsonImportRequest(BaseModel):
    feature_collection: dict
    match_field: str = 'code'
