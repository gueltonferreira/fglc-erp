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

export interface LotsCatalogPayload {
  development: string
  total: number
  source: string
  ordering: string
  lots: AuditLotCatalogEntry[]
}

export interface AuditChecklist {
  position: boolean
  numbering: boolean
  boundaries: boolean
  street: boolean
}

export interface AuditReview {
  lot: number
  validated: boolean
  reviewer: string
  date: string
  notes: string
  checklist: AuditChecklist
  observations?: string
}

export interface AuditStore {
  version: number
  development: string
  total_lots: number
  reviews: AuditReview[]
  updated_at?: string
}

export const AUDIT_STORAGE_KEY = 'fglc:vila-cumbula:cartography-audit'

export function loadAuditStore(): AuditStore {
  try {
    const raw = localStorage.getItem(AUDIT_STORAGE_KEY)
    if (!raw) {
      return { version: 1, development: 'Vila Cumbula', total_lots: 759, reviews: [] }
    }
    return JSON.parse(raw) as AuditStore
  } catch {
    return { version: 1, development: 'Vila Cumbula', total_lots: 759, reviews: [] }
  }
}

export function saveAuditStore(store: AuditStore): void {
  const next = { ...store, updated_at: new Date().toISOString() }
  localStorage.setItem(AUDIT_STORAGE_KEY, JSON.stringify(next))
  downloadAuditJson(next)
}

export function getReviewForLot(store: AuditStore, lot: number): AuditReview | undefined {
  return store.reviews.find((r) => r.lot === lot)
}

export function upsertReview(store: AuditStore, review: AuditReview): AuditStore {
  const reviews = store.reviews.filter((r) => r.lot !== review.lot)
  reviews.push(review)
  reviews.sort((a, b) => a.lot - b.lot)
  return { ...store, reviews, updated_at: new Date().toISOString() }
}

export function countValidated(store: AuditStore): number {
  return store.reviews.filter((r) => r.validated).length
}

export function downloadAuditJson(store: AuditStore, filename = 'vila-cumbula-audit.json'): void {
  const blob = new Blob([JSON.stringify(store, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

export function emptyChecklist(): AuditChecklist {
  return { position: false, numbering: false, boundaries: false, street: false }
}
