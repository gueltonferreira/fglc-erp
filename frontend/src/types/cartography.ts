export interface CartographyManifest {
  development: string
  phase: string
  crs_display: string
  crs_source: string
  image_size: [number, number]
  layers: Record<string, number>
  lot_cells: number
  assets: string[]
}

export interface LotCell {
  id: string
  bbox_px: [number, number, number, number]
  centroid_px: [number, number]
  label_region_px: [number, number, number, number]
  area_px: number
  label: string | null
}

export interface LotCellsPayload {
  count: number
  cells: LotCell[]
}

export type ValidationLayerId =
  | 'limites'
  | 'ruas'
  | 'lotes'
  | 'areas-irregulares'

export const VALIDATION_LAYER_LABELS: Record<ValidationLayerId, string> = {
  limites: 'Limites do terreno',
  ruas: 'Ruas e vias',
  lotes: 'Divisórias de lotes',
  'areas-irregulares': 'Áreas irregulares / ocupação',
}

export interface GeorefPayload {
  crs: string
  affine_pixel_to_utm: {
    easting: { a: number; b: number; tx: number }
    northing: { c: number; d: number; ty: number }
  }
}

export interface LotsCatalogPayload {
  development: string
  total: number
  source: string
  ordering: string
  lots: AuditLotCatalogEntry[]
}

export interface AuditLotCatalogEntry {
  lot: number
  cell_id: string
  bbox_px: [number, number, number, number]
  centroid_px: [number, number]
  centroid_utm: [number, number]
  block: string
  width_m: number
  length_m: number
  area_m2: number
  dimension_label: string
  temp_status: string
  layer: string
}


export const CARTOGRAPHY_BASE = '/cartography/vila-cumbula'

export function georefToSvgMatrix(georef: GeorefPayload): string {
  const { a, b, tx } = georef.affine_pixel_to_utm.easting
  const { c, d, ty } = georef.affine_pixel_to_utm.northing
  const det = a * d - b * c
  const ia = d / det
  const ib = -b / det
  const ic = -c / det
  const id = a / det
  const ie = -(ia * tx + ic * ty)
  const if_ = -(ib * tx + id * ty)
  return `matrix(${ia} ${ib} ${ic} ${id} ${ie} ${if_})`
}
