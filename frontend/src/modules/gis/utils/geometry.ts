import type { GisMapBounds } from '@/modules/gis/types/gis'

export function polygonToPoints(ring: number[][]): string {
  return ring.map(([x, y]) => `${x},${y}`).join(' ')
}

export function computeBoundsFromLots(
  lots: { polygon?: { coordinates: number[][][] } | null }[]
): GisMapBounds | null {
  const bounds: GisMapBounds[] = []
  for (const lot of lots) {
    if (!lot.polygon?.coordinates?.[0]) continue
    const ring = lot.polygon.coordinates[0]
    const xs = ring.map((p) => p[0])
    const ys = ring.map((p) => p[1])
    bounds.push({
      min_x: Math.min(...xs),
      min_y: Math.min(...ys),
      max_x: Math.max(...xs),
      max_y: Math.max(...ys),
    })
  }
  if (!bounds.length) return null
  return {
    min_x: Math.min(...bounds.map((b) => b.min_x)),
    min_y: Math.min(...bounds.map((b) => b.min_y)),
    max_x: Math.max(...bounds.map((b) => b.max_x)),
    max_y: Math.max(...bounds.map((b) => b.max_y)),
  }
}

export function boundsToViewBox(
  bounds: GisMapBounds,
  padding = 20
): string {
  const w = bounds.max_x - bounds.min_x + padding * 2
  const h = bounds.max_y - bounds.min_y + padding * 2
  return `${bounds.min_x - padding} ${bounds.min_y - padding} ${w} ${h}`
}
