import type { Lot } from '@/types/lot'

/** Indica se o lote tem polígono GIS em PostgreSQL (`lots.coordinates`). */
export function lotHasGeometry(lot: Pick<Lot, 'has_geometry' | 'coordinates'>): boolean {
  if (typeof lot.has_geometry === 'boolean') return lot.has_geometry
  if (!lot.coordinates || typeof lot.coordinates !== 'object') return false
  const coords = lot.coordinates as Record<string, unknown>
  const geometry = coords.geometry as { coordinates?: unknown } | undefined
  if (geometry?.coordinates) return true
  if (coords.type === 'Polygon' && coords.coordinates) return true
  if (Array.isArray(coords.polygon) && coords.polygon.length > 0) return true
  return false
}
