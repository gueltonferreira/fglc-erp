import { useEffect, useRef, useState } from 'react'
import { useMap } from '@vis.gl/react-google-maps'
import { Ruler, X } from 'lucide-react'
import { Button } from '@/components/ui/button'

export type MeasureMode = 'off' | 'distance' | 'area'

interface MapMeasureToolProps {
  mode: MeasureMode
  onModeChange: (mode: MeasureMode) => void
}

function formatMeters(meters: number): string {
  if (meters >= 1000) return `${(meters / 1000).toFixed(2)} km`
  return `${meters.toFixed(1)} m`
}

function formatArea(sqMeters: number): string {
  if (sqMeters >= 10_000) return `${(sqMeters / 10_000).toFixed(2)} ha`
  return `${sqMeters.toFixed(1)} m²`
}

export function MapMeasureControls({ mode, onModeChange }: MapMeasureToolProps) {
  return (
    <div className="flex items-center gap-1 rounded-lg border bg-background/95 p-1 shadow-sm backdrop-blur">
      <Button
        type="button"
        size="sm"
        variant={mode === 'distance' ? 'default' : 'ghost'}
        onClick={() => onModeChange(mode === 'distance' ? 'off' : 'distance')}
        title="Medir distância"
      >
        <Ruler className="mr-1 h-4 w-4" />
        Distância
      </Button>
      <Button
        type="button"
        size="sm"
        variant={mode === 'area' ? 'default' : 'ghost'}
        onClick={() => onModeChange(mode === 'area' ? 'off' : 'area')}
        title="Medir área"
      >
        Área
      </Button>
      {mode !== 'off' && (
        <Button type="button" size="icon" variant="ghost" onClick={() => onModeChange('off')} title="Cancelar medição">
          <X className="h-4 w-4" />
        </Button>
      )}
    </div>
  )
}

export function MapMeasureOverlay({ mode }: { mode: MeasureMode }) {
  const map = useMap()
  const [readout, setReadout] = useState<string | null>(null)
  const pointsRef = useRef<google.maps.LatLng[]>([])
  const overlayRef = useRef<google.maps.Polyline | google.maps.Polygon | null>(null)
  const markersRef = useRef<google.maps.Marker[]>([])

  useEffect(() => {
    if (!map || mode === 'off') {
      setReadout(null)
      pointsRef.current = []
      overlayRef.current?.setMap(null)
      overlayRef.current = null
      for (const marker of markersRef.current) marker.setMap(null)
      markersRef.current = []
      return
    }

    pointsRef.current = []
    setReadout(mode === 'distance' ? 'Clique para definir pontos da distância' : 'Clique para definir vértices da área')

    const clearOverlay = () => {
      overlayRef.current?.setMap(null)
      overlayRef.current = null
      for (const marker of markersRef.current) marker.setMap(null)
      markersRef.current = []
    }

    const listener = map.addListener('click', (event: google.maps.MapMouseEvent) => {
      if (!event.latLng) return
      pointsRef.current.push(event.latLng)

      const marker = new google.maps.Marker({
        position: event.latLng,
        map,
        icon: {
          path: google.maps.SymbolPath.CIRCLE,
          scale: 4,
          fillColor: '#2563eb',
          fillOpacity: 1,
          strokeColor: '#fff',
          strokeWeight: 1,
        },
        clickable: false,
      })
      markersRef.current.push(marker)

      clearOverlay()
      const points = pointsRef.current

      if (mode === 'distance') {
        if (points.length < 2) {
          setReadout('Adicione pelo menos 2 pontos')
          return
        }
        const line = new google.maps.Polyline({
          path: points,
          strokeColor: '#2563eb',
          strokeWeight: 2,
          map,
        })
        overlayRef.current = line
        const length = google.maps.geometry.spherical.computeLength(points)
        setReadout(`Distância: ${formatMeters(length)}`)
        return
      }

      if (points.length < 3) {
        if (points.length >= 2) {
          const line = new google.maps.Polyline({
            path: points,
            strokeColor: '#16a34a',
            strokeWeight: 2,
            map,
          })
          overlayRef.current = line
        }
        setReadout('Adicione pelo menos 3 pontos para área')
        return
      }

      const polygon = new google.maps.Polygon({
        paths: points,
        strokeColor: '#16a34a',
        strokeWeight: 2,
        fillColor: '#22c55e',
        fillOpacity: 0.2,
        map,
      })
      overlayRef.current = polygon
      const area = google.maps.geometry.spherical.computeArea(points)
      setReadout(`Área: ${formatArea(area)}`)
    })

    return () => {
      listener.remove()
      clearOverlay()
      pointsRef.current = []
    }
  }, [map, mode])

  if (!readout || mode === 'off') return null

  return (
    <div className="pointer-events-none absolute bottom-3 left-1/2 z-20 -translate-x-1/2 rounded-lg border bg-background/95 px-4 py-2 text-sm font-medium shadow-lg backdrop-blur">
      {readout}
      <span className="ml-2 text-xs font-normal text-muted-foreground">· clique no X para limpar</span>
    </div>
  )
}
