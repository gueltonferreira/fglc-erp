import { LotPolygon } from '@/modules/gis/components/LotPolygon'
import type { GisLayerState, GisLotObject, GisMapBounds, GisStatusThemeItem, MapViewport } from '@/modules/gis/types/gis'
import { boundsToViewBox } from '@/modules/gis/utils/geometry'
import { useCallback, useRef } from 'react'

interface MapCanvasProps {
  lots: GisLotObject[]
  bounds: GisMapBounds | null
  theme: GisStatusThemeItem[]
  layers: GisLayerState[]
  viewport: MapViewport
  selectedIds: Set<string>
  highlightedIds?: Set<string>
  onLotClick: (lot: GisLotObject, multi: boolean) => void
  onPan: (dx: number, dy: number) => void
  onZoom: (delta: number, cx: number, cy: number) => void
  setIsPanning: (v: boolean) => void
}

export function MapCanvas({
  lots,
  bounds,
  theme,
  layers,
  viewport,
  selectedIds,
  highlightedIds,
  onLotClick,
  onPan,
  onZoom,
  setIsPanning,
}: MapCanvasProps) {
  const svgRef = useRef<SVGSVGElement>(null)
  const panStart = useRef<{ x: number; y: number } | null>(null)

  const showLots = layers.find((l) => l.id === 'lots')?.visible !== false
  const showLabels = layers.find((l) => l.id === 'labels')?.visible !== false
  const showGrid = layers.find((l) => l.id === 'grid')?.visible !== false

  const viewBox = bounds
    ? boundsToViewBox(bounds)
    : '0 0 1000 800'

  const handleWheel = useCallback(
    (e: React.WheelEvent) => {
      e.preventDefault()
      const rect = svgRef.current?.getBoundingClientRect()
      if (!rect) return
      const cx = e.clientX - rect.left
      const cy = e.clientY - rect.top
      onZoom(e.deltaY > 0 ? -0.1 : 0.1, cx, cy)
    },
    [onZoom]
  )

  const handlePointerDown = (e: React.PointerEvent) => {
    if (e.button !== 0) return
    panStart.current = { x: e.clientX, y: e.clientY }
    setIsPanning(true)
    ;(e.target as Element).setPointerCapture?.(e.pointerId)
  }

  const handlePointerMove = (e: React.PointerEvent) => {
    if (!panStart.current) return
    const dx = e.clientX - panStart.current.x
    const dy = e.clientY - panStart.current.y
    panStart.current = { x: e.clientX, y: e.clientY }
    onPan(dx / viewport.scale, dy / viewport.scale)
  }

  const handlePointerUp = () => {
    panStart.current = null
    setIsPanning(false)
  }

  const hasHighlight = highlightedIds && highlightedIds.size > 0

  return (
    <div className="relative h-full min-h-[480px] w-full overflow-hidden rounded-lg border bg-muted/30">
      <svg
        ref={svgRef}
        className="h-full w-full touch-none"
        viewBox={viewBox}
        style={
          {
            transform: `translate(${viewport.x}px, ${viewport.y}px) scale(${viewport.scale})`,
            transformOrigin: '0 0',
            '--gis-scale': viewport.scale,
          } as React.CSSProperties
        }
        onWheel={handleWheel}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerLeave={handlePointerUp}
      >
        {showGrid && bounds && (
          <defs>
            <pattern id="gis-grid" width="50" height="50" patternUnits="userSpaceOnUse">
              <path d="M 50 0 L 0 0 0 50" fill="none" stroke="currentColor" strokeOpacity="0.08" />
            </pattern>
          </defs>
        )}
        {showGrid && bounds && (
          <rect
            x={bounds.min_x}
            y={bounds.min_y}
            width={bounds.max_x - bounds.min_x}
            height={bounds.max_y - bounds.min_y}
            fill="url(#gis-grid)"
          />
        )}

        {showLots &&
          lots.map((lot) => (
            <LotPolygon
              key={lot.id}
              lot={lot}
              theme={theme}
              selected={selectedIds.has(lot.id)}
              dimmed={hasHighlight ? !highlightedIds!.has(lot.id) : false}
              showLabel={showLabels}
              onClick={onLotClick}
            />
          ))}
      </svg>

      {lots.filter((l) => l.has_geometry).length === 0 && (
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center bg-background/60 p-6 text-center">
          <div>
            <p className="font-medium">Sem geometrias no mapa</p>
            <p className="mt-1 text-sm text-muted-foreground">
              Importe o parcelamento via GeoJSON para visualizar os lotes. Os {lots.length} lotes
              estão registados sem polígonos.
            </p>
          </div>
        </div>
      )}
    </div>
  )
}
