export interface GisPolygon {
  type: string
  coordinates: number[][][]
}

export interface GisLotObject {
  id: string
  code: string | null
  lot_number: string
  block: string | null
  polygon: GisPolygon | null
  centroid: number[] | null
  area: string
  status: string
  deal_id: string | null
  client_id: string | null
  workflow_id: string | null
  client_name: string | null
  price: string | null
  has_geometry: boolean
}

export interface GisStatusThemeItem {
  status: string
  label: string
  stroke: string
  fill: string
  fill_opacity: string
}

export interface GisMapBounds {
  min_x: number
  min_y: number
  max_x: number
  max_y: number
}

export interface GisLayerState {
  id: string
  label: string
  visible: boolean
}

export interface GisMapData {
  development_id: string
  development_name: string
  development_code: string
  lots: GisLotObject[]
  bounds: GisMapBounds | null
  theme: GisStatusThemeItem[]
  layers: GisLayerState[]
  lots_with_geometry: number
  lots_total: number
}

export interface GisSearchFilters {
  code?: string
  client?: string
  block?: string
  status?: string
}

export interface GisLotDossier {
  lot_id: string
  code: string | null
  lot_number: string
  block: string | null
  area: string
  status: string
  notes: string | null
  client: {
    id: string
    full_name: string
    client_number: string | null
    phone: string | null
    email: string | null
  } | null
  deal: {
    id: string
    reference_number: string
    current_state: string
    current_state_label: string | null
  } | null
  workflow_state: string | null
  payments: Array<{
    id: string
    installment_number: number | null
    amount_due: string
    amount_paid: string
    status: string
    due_date: string
  }>
  contracts: Array<{
    id: string
    contract_number: string
    status: string
    total_amount: string
    signed_at: string | null
  }>
  documents: Array<{
    id: string
    title: string
    document_type: string
    created_at: string
  }>
  timeline: Array<{
    id: string
    action: string
    created_at: string
    user_name?: string | null
    details?: Record<string, unknown> | null
  }>
}

export interface MapViewport {
  x: number
  y: number
  scale: number
}
