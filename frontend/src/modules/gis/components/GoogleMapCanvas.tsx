import { MapSkeleton } from '@/components/feedback/LoadingScreen'
import { APIProvider, Map, useMap } from '@vis.gl/react-google-maps'
import { useCallback, useEffect, useMemo, useRef, useState, type RefObject } from 'react'
import {
  DEFAULT_MAP_CENTER,
  DEFAULT_MAP_ZOOM,
  type GoogleMapTypeId,
} from '@/modules/gis/config/maps'
import { useGoogleMapsCredentials } from '@/modules/gis/hooks/useGoogleMapsCredentials'
import { MapGeometryEmptyState } from '@/modules/gis/components/MapGeometryEmptyState'
import { MapMeasureOverlay, type MeasureMode } from '@/modules/gis/components/MapMeasureTool'
import { MapDrawOverlay, type DrawMode } from '@/modules/gis/components/MapDrawTool'
import { themeForStatus } from '@/modules/gis/theme/status-theme'
import { lotTooltipHtml } from '@/modules/gis/utils/lot-tooltip'
import type {
  GisLayerState,
  GisLatLng,
  GisLatLngBounds,
  GisLotObject,
  GisStatusThemeItem,
} from '@/modules/gis/types/gis'

export interface GoogleMapCanvasHandle {
  zoomIn: () => void
  zoomOut: () => void
  resetView: () => void
  fitBounds: () => void
  focusLot: (centroid: GisLatLng) => void
  enterFullscreen: () => void
}

interface GoogleMapCanvasProps {
  lots: GisLotObject[]
  boundsWgs84: GisLatLngBounds | null
  mapCenter: GisLatLng | null
  theme: GisStatusThemeItem[]
  layers: GisLayerState[]
  mapType: GoogleMapTypeId
  selectedIds: Set<string>
  highlightedIds?: Set<string>
  focusedId?: string | null
  visibleStatuses: Set<string>
  measureMode: MeasureMode
  drawMode?: DrawMode
  onLotClick: (lot: GisLotObject, multi: boolean) => void
  onLotHover?: (lot: GisLotObject | null) => void
  onZoomChange?: (zoom: number) => void
  mapRef?: RefObject<GoogleMapCanvasHandle | null>
  lotsTotal?: number
  lotsWithGeometry?: number
  canImport?: boolean
  onImportClick?: () => void
}

function polygonPaths(lot: GisLotObject): google.maps.LatLngLiteral[] | null {
  const ring = lot.polygon_wgs84?.coordinates?.[0]
  if (!ring?.length) return null
  return ring.map(([lng, lat]) => ({ lat, lng }))
}

function LotPolygons({
  lots,
  theme,
  layers,
  selectedIds,
  highlightedIds,
  focusedId,
  visibleStatuses,
  measureMode,
  drawMode = 'off',
  onLotClick,
  onLotHover,
}: Pick<
  GoogleMapCanvasProps,
  | 'lots'
  | 'theme'
  | 'layers'
  | 'selectedIds'
  | 'highlightedIds'
  | 'focusedId'
  | 'visibleStatuses'
  | 'measureMode'
  | 'drawMode'
  | 'onLotClick'
  | 'onLotHover'
>) {
  const map = useMap()
  const infoWindowRef = useRef<google.maps.InfoWindow | null>(null)
  const polygonRefs = useRef(new globalThis.Map<string, google.maps.Polygon>())
  const lotsByIdRef = useRef(new globalThis.Map<string, GisLotObject>())
  const onLotClickRef = useRef(onLotClick)
  const onLotHoverRef = useRef(onLotHover)
  const showLots = layers.find((layer) => layer.id === 'lots')?.visible !== false
  const measuring = measureMode !== 'off'
  const drawing = drawMode !== 'off'

  onLotClickRef.current = onLotClick
  onLotHoverRef.current = onLotHover

  const visibleLots = useMemo(
    () => lots.filter((lot) => visibleStatuses.has(lot.status)),
    [lots, visibleStatuses],
  )

  useEffect(() => {
    if (!map || !showLots) {
      for (const polygon of polygonRefs.current.values()) polygon.setMap(null)
      return
    }

    if (!infoWindowRef.current) {
      infoWindowRef.current = new google.maps.InfoWindow({ disableAutoPan: true })
    }
    const infoWindow = infoWindowRef.current
    const activeIds = new Set<string>()

    for (const lot of visibleLots) {
      lotsByIdRef.current.set(lot.id, lot)
      const paths = polygonPaths(lot)
      if (!paths) continue
      activeIds.add(lot.id)

      const style = themeForStatus(lot.status, theme)
      const selected = selectedIds.has(lot.id)
      const highlighted = highlightedIds?.has(lot.id)
      const focused = focusedId === lot.id
      const options: google.maps.PolygonOptions = {
        paths,
        fillColor: style.fill,
        fillOpacity: Number.parseFloat(style.fillOpacity),
        strokeColor: style.stroke,
        strokeWeight: focused ? 3 : selected || highlighted ? 2 : 1,
        strokeOpacity: focused ? 1 : 0.9,
        zIndex: focused ? 30 : selected ? 20 : highlighted ? 15 : 10,
        clickable: !measuring && !drawing,
      }

      let polygon = polygonRefs.current.get(lot.id)
      if (!polygon) {
        polygon = new google.maps.Polygon({ ...options, map })
        polygon.addListener('click', (event: google.maps.MapMouseEvent) => {
          if (measuring) return
          const currentLot = lotsByIdRef.current.get(lot.id)
          if (!currentLot) return
          const domEvent = event.domEvent as MouseEvent | undefined
          onLotClickRef.current(
            currentLot,
            Boolean(domEvent?.shiftKey || domEvent?.metaKey || domEvent?.ctrlKey),
          )
        })
        polygon.addListener('mouseover', (event: google.maps.MapMouseEvent) => {
          if (measuring || !event.latLng) return
          const currentLot = lotsByIdRef.current.get(lot.id)
          if (!currentLot) return
          infoWindow.setContent(lotTooltipHtml(currentLot))
          infoWindow.setPosition(event.latLng)
          infoWindow.open({ map, shouldFocus: false })
          onLotHoverRef.current?.(currentLot)
        })
        polygon.addListener('mouseout', () => {
          infoWindow.close()
          onLotHoverRef.current?.(null)
        })
        polygonRefs.current.set(lot.id, polygon)
      } else {
        polygon.setOptions(options)
        polygon.setMap(map)
      }
    }

    for (const [id, polygon] of [...polygonRefs.current.entries()]) {
      if (!activeIds.has(id)) {
        polygon.setMap(null)
        polygonRefs.current.delete(id)
      }
    }
  }, [
    map,
    visibleLots,
    theme,
    selectedIds,
    highlightedIds,
    focusedId,
    showLots,
    measuring,
    drawing,
  ])

  useEffect(() => {
    const polygons = polygonRefs.current
    return () => {
      for (const polygon of polygons.values()) polygon.setMap(null)
      polygons.clear()
    }
  }, [])

  return null
}

function LotLabels({
  lots,
  layers,
  visibleStatuses,
}: Pick<GoogleMapCanvasProps, 'lots' | 'layers' | 'visibleStatuses'>) {
  const map = useMap()
  const markerRefs = useRef(new globalThis.Map<string, google.maps.Marker>())
  const showLabels = layers.find((layer) => layer.id === 'labels')?.visible !== false

  const visibleLots = useMemo(
    () => lots.filter((lot) => visibleStatuses.has(lot.status) && lot.centroid_wgs84),
    [lots, visibleStatuses],
  )

  useEffect(() => {
    if (!map || !showLabels) {
      for (const marker of markerRefs.current.values()) marker.setMap(null)
      return
    }

    const activeIds = new Set<string>()

    for (const lot of visibleLots) {
      if (!lot.centroid_wgs84) continue
      activeIds.add(lot.id)

      let marker = markerRefs.current.get(lot.id)
      if (!marker) {
        marker = new google.maps.Marker({
          position: lot.centroid_wgs84,
          map,
          label: {
            text: lot.lot_number,
            color: '#1e293b',
            fontSize: '10px',
            fontWeight: '600',
          },
          icon: {
            path: google.maps.SymbolPath.CIRCLE,
            scale: 0,
          },
          clickable: false,
          zIndex: 5,
        })
        markerRefs.current.set(lot.id, marker)
      } else {
        marker.setPosition(lot.centroid_wgs84)
        marker.setMap(map)
      }
    }

    for (const [id, marker] of [...markerRefs.current.entries()]) {
      if (!activeIds.has(id)) {
        marker.setMap(null)
        markerRefs.current.delete(id)
      }
    }
  }, [map, visibleLots, showLabels])

  useEffect(() => {
    const markers = markerRefs.current
    return () => {
      for (const marker of markers.values()) marker.setMap(null)
      markers.clear()
    }
  }, [])

  return null
}

function MapController({
  boundsWgs84,
  mapCenter,
  mapType,
  onZoomChange,
  mapRef,
  containerRef,
}: {
  boundsWgs84: GisLatLngBounds | null
  mapCenter: GisLatLng | null
  mapType: GoogleMapTypeId
  onZoomChange?: (zoom: number) => void
  mapRef?: RefObject<GoogleMapCanvasHandle | null>
  containerRef: RefObject<HTMLDivElement | null>
}) {
  const map = useMap()
  const initialFitDone = useRef(false)
  const defaultCenter = mapCenter ?? DEFAULT_MAP_CENTER

  const fitBounds = useCallback(() => {
    if (!map || !boundsWgs84) return
    const bounds = new google.maps.LatLngBounds(
      { lat: boundsWgs84.south, lng: boundsWgs84.west },
      { lat: boundsWgs84.north, lng: boundsWgs84.east },
    )
    map.fitBounds(bounds, 48)
  }, [map, boundsWgs84])

  useEffect(() => {
    if (!map) return
    map.setMapTypeId(mapType)
  }, [map, mapType])

  useEffect(() => {
    if (!map || initialFitDone.current) return
    if (boundsWgs84) {
      fitBounds()
      initialFitDone.current = true
      return
    }
    map.setCenter(defaultCenter)
    map.setZoom(DEFAULT_MAP_ZOOM)
    initialFitDone.current = true
  }, [map, boundsWgs84, defaultCenter, fitBounds])

  useEffect(() => {
    if (!map || !onZoomChange) return
    const listener = map.addListener('zoom_changed', () => {
      const zoom = map.getZoom()
      if (zoom != null) onZoomChange(zoom)
    })
    onZoomChange(map.getZoom() ?? DEFAULT_MAP_ZOOM)
    return () => listener.remove()
  }, [map, onZoomChange])

  useEffect(() => {
    if (!map || !mapRef) return

    const handle: GoogleMapCanvasHandle = {
      zoomIn: () => {
        const zoom = map.getZoom() ?? DEFAULT_MAP_ZOOM
        map.setZoom(zoom + 1)
      },
      zoomOut: () => {
        const zoom = map.getZoom() ?? DEFAULT_MAP_ZOOM
        map.setZoom(Math.max(1, zoom - 1))
      },
      resetView: () => {
        if (boundsWgs84) {
          fitBounds()
          return
        }
        map.setCenter(defaultCenter)
        map.setZoom(DEFAULT_MAP_ZOOM)
      },
      fitBounds,
      focusLot: (centroid) => {
        map.panTo(centroid)
        const zoom = map.getZoom() ?? DEFAULT_MAP_ZOOM
        if (zoom < 17) map.setZoom(17)
      },
      enterFullscreen: () => {
        const container = containerRef.current
        if (!container) return
        void container.requestFullscreen?.()
      },
    }

    mapRef.current = handle
    return () => {
      if (mapRef.current === handle) mapRef.current = null
    }
  }, [map, mapRef, boundsWgs84, defaultCenter, fitBounds, containerRef])

  return null
}

export function GoogleMapCanvas({
  lots,
  boundsWgs84,
  mapCenter,
  theme,
  layers,
  mapType,
  selectedIds,
  highlightedIds,
  focusedId,
  visibleStatuses,
  measureMode,
  drawMode = 'off',
  onLotClick,
  onLotHover,
  onZoomChange,
  mapRef,
  lotsTotal = 0,
  lotsWithGeometry = 0,
  canImport = false,
  onImportClick,
}: GoogleMapCanvasProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const [localMapRef] = useState(() => ({ current: null as GoogleMapCanvasHandle | null }))
  const effectiveRef = mapRef ?? localMapRef
  const { apiKey, mapId, loading, configured } = useGoogleMapsCredentials()

  const defaultCenter = useMemo(() => mapCenter ?? DEFAULT_MAP_CENTER, [mapCenter])

  if (loading) {
    return <MapSkeleton />
  }

  if (!configured) {
    return (
      <div className="flex h-full min-h-[420px] items-center justify-center rounded-lg border border-dashed bg-muted/30 p-6 text-center">
        <div className="max-w-md space-y-3">
          <p className="font-medium">Google Maps não configurado</p>
          <p className="text-sm text-muted-foreground">
            Defina a chave API no ficheiro <code className="text-xs">.env</code> na raiz do
            projecto:
          </p>
          <pre className="rounded bg-muted p-3 text-left text-xs">VITE_GOOGLE_MAPS_API_KEY=sua-chave-aqui</pre>
          <p className="text-xs text-muted-foreground">
            Execute <code className="text-xs">./scripts/setup-env.sh</code> e consulte{' '}
            <code className="text-xs">docs/GIS.md</code>.
          </p>
        </div>
      </div>
    )
  }

  return (
    <div ref={containerRef} className="relative h-full min-h-[420px] overflow-hidden rounded-lg border">
      <MapGeometryEmptyState
        lotsTotal={lotsTotal}
        lotsWithGeometry={lotsWithGeometry}
        canImport={canImport}
        onImport={() => onImportClick?.()}
      />
      <APIProvider apiKey={apiKey} libraries={['geometry', 'drawing']}>
        <Map
          defaultCenter={defaultCenter}
          defaultZoom={DEFAULT_MAP_ZOOM}
          mapId={mapId}
          gestureHandling="greedy"
          fullscreenControl={false}
          mapTypeControl={false}
          streetViewControl={false}
          zoomControl={false}
          className="h-full w-full"
        >
          <MapController
            boundsWgs84={boundsWgs84}
            mapCenter={mapCenter}
            mapType={mapType}
            onZoomChange={onZoomChange}
            mapRef={effectiveRef}
            containerRef={containerRef}
          />
          <LotPolygons
            lots={lots}
            theme={theme}
            layers={layers}
            selectedIds={selectedIds}
            highlightedIds={highlightedIds}
            focusedId={focusedId}
            visibleStatuses={visibleStatuses}
            measureMode={measureMode}
            drawMode={drawMode}
            onLotClick={onLotClick}
            onLotHover={onLotHover}
          />
          <LotLabels lots={lots} layers={layers} visibleStatuses={visibleStatuses} />
          <MapMeasureOverlay mode={measureMode} />
          <MapDrawOverlay mode={drawMode} />
        </Map>
      </APIProvider>
    </div>
  )
}
