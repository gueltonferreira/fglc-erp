from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class GisLatLng(BaseModel):
    lat: float
    lng: float


class GisLatLngBounds(BaseModel):
    south: float
    north: float
    west: float
    east: float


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
    polygon_wgs84: GisPolygon | None = None
    centroid: list[float] | None = None
    centroid_wgs84: GisLatLng | None = None
    width: Decimal | None = None
    length: Decimal | None = None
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


class DevelopmentMapResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    development_id: UUID
    name: str
    source_type: str
    reference_file_path: str | None = None
    lot_match_field: str
    viewport_config: dict | None = None
    metadata_json: dict | None = None
    is_active: bool
    imported_at: datetime | None = None
    notes: str | None = None


class GisMapResponse(BaseModel):
    development_id: UUID
    development_name: str
    development_code: str
    development_map: DevelopmentMapResponse | None = None
    lots: list[GisLotObject]
    bounds: GisMapBounds | None = None
    bounds_wgs84: GisLatLngBounds | None = None
    map_center: GisLatLng | None = None
    theme: list[GisStatusThemeItem]
    layers: list[GisLayerState]
    lots_with_geometry: int
    lots_total: int


class GisSearchRequest(BaseModel):
    development_id: UUID
    code: str | None = None
    client: str | None = None
    owner: str | None = None
    phone: str | None = None
    contract: str | None = None
    block: str | None = None
    status: str | None = None
    dimension: str | None = None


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


class GisDossierLead(BaseModel):
    id: UUID
    lead_number: str
    full_name: str
    phone: str | None = None
    email: str | None = None
    status: str


class GisDossierReservation(BaseModel):
    id: UUID
    reservation_number: str
    status: str
    valid_until: str | None = None
    client_name: str | None = None


class GisDossierBalance(BaseModel):
    total_due: Decimal
    total_paid: Decimal
    outstanding: Decimal


class GisDossierLocation(BaseModel):
    utm_easting: float | None = None
    utm_northing: float | None = None
    crs: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    label: str | None = None


class GisLotDossier(BaseModel):
    lot_id: UUID
    code: str | None
    lot_number: str
    block: str | None
    width: Decimal | None = None
    length: Decimal | None = None
    area: Decimal
    price: Decimal | None = None
    status: str
    notes: str | None
    development_id: UUID | None = None
    development_name: str | None = None
    client: GisDossierClient | None = None
    lead: GisDossierLead | None = None
    reservation: GisDossierReservation | None = None
    balance: GisDossierBalance | None = None
    location: GisDossierLocation | None = None
    deal: GisDossierDeal | None = None
    workflow_state: str | None = None
    payments: list[GisDossierPayment] = Field(default_factory=list)
    contracts: list[GisDossierContract] = Field(default_factory=list)
    documents: list[GisDossierDocument] = Field(default_factory=list)
    timeline: list[GisDossierTimelineItem] = Field(default_factory=list)


class GisGeoJsonImportRequest(BaseModel):
    feature_collection: dict
    match_field: str = 'code'
