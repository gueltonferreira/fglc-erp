import { useCallback, useState } from 'react'
import type { MapViewport } from '@/modules/gis/types/gis'

const MIN_SCALE = 0.2
const MAX_SCALE = 8

export function useMapViewport(initial?: Partial<MapViewport>) {
  const [viewport, setViewport] = useState<MapViewport>({
    x: initial?.x ?? 0,
    y: initial?.y ?? 0,
    scale: initial?.scale ?? 1,
  })
  const [isPanning, setIsPanning] = useState(false)

  const zoom = useCallback((delta: number, cx = 0, cy = 0) => {
    setViewport((v) => {
      const nextScale = Math.min(MAX_SCALE, Math.max(MIN_SCALE, v.scale * (1 + delta)))
      const ratio = nextScale / v.scale
      return {
        scale: nextScale,
        x: cx - (cx - v.x) * ratio,
        y: cy - (cy - v.y) * ratio,
      }
    })
  }, [])

  const pan = useCallback((dx: number, dy: number) => {
    setViewport((v) => ({ ...v, x: v.x + dx, y: v.y + dy }))
  }, [])

  const reset = useCallback(() => {
    setViewport({ x: 0, y: 0, scale: 1 })
  }, [])

  return { viewport, setViewport, zoom, pan, reset, isPanning, setIsPanning }
}
