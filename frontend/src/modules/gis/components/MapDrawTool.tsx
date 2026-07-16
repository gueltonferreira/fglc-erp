import { useEffect, useRef } from 'react'
import { useMap } from '@vis.gl/react-google-maps'
import { Pencil, X } from 'lucide-react'
import { Button } from '@/components/ui/button'

export type DrawMode = 'off' | 'polygon' | 'polyline' | 'marker'

function setDrawingManagerMap(manager: google.maps.drawing.DrawingManager | null, map: google.maps.Map | null) {
  if (!manager) return
  ;(manager as unknown as { setMap: (m: google.maps.Map | null) => void }).setMap(map)
}

interface MapDrawControlsProps {
  mode: DrawMode
  onModeChange: (mode: DrawMode) => void
  enabled?: boolean
}

export function MapDrawControls({ mode, onModeChange, enabled = true }: MapDrawControlsProps) {
  if (!enabled) return null

  return (
    <div className="flex items-center gap-1 rounded-lg border bg-background/95 p-1 shadow-sm backdrop-blur">
      <Button
        type="button"
        size="sm"
        variant={mode === 'polygon' ? 'default' : 'ghost'}
        onClick={() => onModeChange(mode === 'polygon' ? 'off' : 'polygon')}
        title="Desenhar polígono"
      >
        <Pencil className="mr-1 h-4 w-4" />
        Polígono
      </Button>
      <Button
        type="button"
        size="sm"
        variant={mode === 'polyline' ? 'default' : 'ghost'}
        onClick={() => onModeChange(mode === 'polyline' ? 'off' : 'polyline')}
        title="Desenhar linha"
      >
        Linha
      </Button>
      <Button
        type="button"
        size="sm"
        variant={mode === 'marker' ? 'default' : 'ghost'}
        onClick={() => onModeChange(mode === 'marker' ? 'off' : 'marker')}
        title="Marcador"
      >
        Marcador
      </Button>
      {mode !== 'off' && (
        <Button type="button" size="icon" variant="ghost" onClick={() => onModeChange('off')} title="Cancelar desenho">
          <X className="h-4 w-4" />
        </Button>
      )}
    </div>
  )
}

export function MapDrawOverlay({ mode }: { mode: DrawMode }) {
  const map = useMap()
  const managerRef = useRef<google.maps.drawing.DrawingManager | null>(null)

  useEffect(() => {
    if (!map || mode === 'off') {
      setDrawingManagerMap(managerRef.current, null)
      managerRef.current = null
      return
    }

    const drawingMode =
      mode === 'polygon'
        ? google.maps.drawing.OverlayType.POLYGON
        : mode === 'polyline'
          ? google.maps.drawing.OverlayType.POLYLINE
          : google.maps.drawing.OverlayType.MARKER

    const ManagerCtor = google.maps.drawing.DrawingManager as unknown as new (
      options?: Record<string, unknown>,
    ) => google.maps.drawing.DrawingManager

    const manager = new ManagerCtor({
      drawingMode,
      drawingControl: false,
      polygonOptions: {
        fillColor: '#3b82f6',
        fillOpacity: 0.25,
        strokeColor: '#2563eb',
        strokeWeight: 2,
        clickable: false,
        editable: true,
      },
      polylineOptions: {
        strokeColor: '#2563eb',
        strokeWeight: 2,
        clickable: false,
        editable: true,
      },
      markerOptions: {
        draggable: true,
      },
    })
    setDrawingManagerMap(manager, map)
    managerRef.current = manager

    return () => {
      setDrawingManagerMap(manager, null)
      managerRef.current = null
    }
  }, [map, mode])

  if (mode === 'off') return null

  return (
    <div className="pointer-events-none absolute bottom-3 right-3 z-20 rounded-lg border bg-background/95 px-3 py-2 text-xs text-muted-foreground shadow-lg backdrop-blur">
      Modo desenho activo — use para anotações no mapa
    </div>
  )
}
