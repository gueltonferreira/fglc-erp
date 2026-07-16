import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { EmptyState } from '@/components/common/EmptyState'
import { MapSkeleton } from '@/components/feedback/LoadingScreen'
import { Can } from '@/components/auth/Can'
import { Button } from '@/components/ui/button'
import { GoogleMapCanvas, type GoogleMapCanvasHandle } from '@/modules/gis/components/GoogleMapCanvas'
import { GoogleMapToolbar } from '@/modules/gis/components/GoogleMapToolbar'
import { MapDevelopmentStats } from '@/modules/gis/components/MapDevelopmentStats'
import { MapGeoJsonImportDialog } from '@/modules/gis/components/MapGeoJsonImportDialog'
import { MapLegend } from '@/modules/gis/components/MapLegend'
import { LayerManager } from '@/modules/gis/components/LayerManager'
import { MapMeasureControls, type MeasureMode } from '@/modules/gis/components/MapMeasureTool'
import { MapDrawControls, type DrawMode } from '@/modules/gis/components/MapDrawTool'
import { MapStatusLayers } from '@/modules/gis/components/MapStatusLayers'
import { SearchPanel } from '@/modules/gis/components/SearchPanel'
import { LotMapSidePanel } from '@/modules/gis/components/LotMapSidePanel'
import type { GoogleMapTypeId } from '@/modules/gis/config/maps'
import { GIS_FILTER_STATUSES } from '@/modules/gis/theme/status-theme'
import { useDevelopmentMapData, useLotDossier, invalidateGisMapQueries } from '@/modules/gis/hooks/useDevelopmentMap'
import { GIS_MAP_POLL_MS } from '@/modules/gis/query-keys'
import { useMapSelection } from '@/modules/gis/hooks/useMapSelection'
import { gisService } from '@/modules/gis/services/gis'
import type { GisLayerState, GisLotObject, GisSearchFilters } from '@/modules/gis/types/gis'
import { notify } from '@/lib/notify'
import { useAuth } from '@/contexts/AuthContext'
import { developmentService } from '@/services/resources'
import { PERMISSIONS } from '@/types/auth'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'

export interface InteractiveDevelopmentMapProps {
  developmentId?: string
  initialLotId?: string | null
  showDevelopmentSelector?: boolean
  className?: string
}

const DEFAULT_VISIBLE_STATUSES = new Set<string>(GIS_FILTER_STATUSES)

export function InteractiveDevelopmentMap({
  developmentId: controlledDevelopmentId,
  initialLotId,
  showDevelopmentSelector = true,
  className,
}: InteractiveDevelopmentMapProps) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [searchParams, setSearchParams] = useSearchParams()
  const developmentId = controlledDevelopmentId ?? searchParams.get('development') ?? ''
  const lotParam = initialLotId ?? searchParams.get('lot')
  const importParam = searchParams.get('import')
  const previewParam = searchParams.get('preview')

  const [layers, setLayers] = useState<GisLayerState[]>([])
  const [visibleStatuses, setVisibleStatuses] = useState<Set<string>>(
    () => new Set(DEFAULT_VISIBLE_STATUSES),
  )
  const [filters, setFilters] = useState<GisSearchFilters>({})
  const [searchResultIds, setSearchResultIds] = useState<Set<string> | null>(null)
  const [importOpen, setImportOpen] = useState(false)
  const [importDismissed, setImportDismissed] = useState(false)
  const [mapType, setMapType] = useState<GoogleMapTypeId>('satellite')
  const [mapZoom, setMapZoom] = useState(16)
  const [lotSearch, setLotSearch] = useState('')
  const [measureMode, setMeasureMode] = useState<MeasureMode>('off')
  const [drawMode, setDrawMode] = useState<DrawMode>('off')
  const [showSidePanel, setShowSidePanel] = useState(previewParam === '1')

  const mapHandleRef = useRef<GoogleMapCanvasHandle | null>(null)
  const { hasPermission } = useAuth()
  const canManageGeometry = hasPermission(PERMISSIONS.LOTS_UPDATE)
  const canViewLots = hasPermission(PERMISSIONS.LOTS_VIEW)
  const { selectedIds, focusedId, toggle, clear, selectionCount, setFocusedId } = useMapSelection()

  useEffect(() => {
    if (lotParam) {
      setFocusedId(lotParam)
      if (previewParam === '1') setShowSidePanel(true)
    }
  }, [lotParam, previewParam, setFocusedId])

  useEffect(() => {
    const onFocus = () => {
      if (developmentId) invalidateGisMapQueries(queryClient, developmentId)
    }
    window.addEventListener('focus', onFocus)
    return () => window.removeEventListener('focus', onFocus)
  }, [developmentId, queryClient])

  const { data: developments } = useQuery({
    queryKey: ['developments', 'map'],
    queryFn: () => developmentService.list({ limit: 200 }),
    enabled: showDevelopmentSelector,
  })

  useEffect(() => {
    if (developmentId || !developments?.items?.length) return
    setSearchParams({ development: developments.items[0].id }, { replace: true })
  }, [developmentId, developments, setSearchParams])

  const { data: mapData, isLoading } = useDevelopmentMapData(developmentId)
  const { data: dossier, isLoading: dossierLoading } = useLotDossier(
    showSidePanel ? focusedId : null,
  )

  const displayLayers = layers.length ? layers : mapData?.layers ?? []
  const lots = mapData?.lots ?? []
  const needsImport =
    !!mapData && mapData.lots_total > 0 && mapData.lots_with_geometry < mapData.lots_total
  const importRequired = !!mapData && mapData.lots_total > 0 && mapData.lots_with_geometry === 0

  useEffect(() => {
    if (importParam === '1' && developmentId) setImportOpen(true)
  }, [importParam, developmentId])

  useEffect(() => {
    if (!mapData || importDismissed || importOpen) return
    if (importRequired) setImportOpen(true)
  }, [mapData, importRequired, importDismissed, importOpen])

  const openImportWizard = useCallback(() => {
    setImportOpen(true)
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev)
      if (developmentId) next.set('development', developmentId)
      next.set('import', '1')
      return next
    })
  }, [developmentId, setSearchParams])

  const closeImportWizard = useCallback(
    (open: boolean) => {
      setImportOpen(open)
      if (!open) {
        setImportDismissed(true)
        setSearchParams((prev) => {
          const next = new URLSearchParams(prev)
          next.delete('import')
          return next
        })
      }
    },
    [setSearchParams],
  )

  const lotsById = useMemo(() => new Map(lots.map((lot) => [lot.id, lot])), [lots])

  const statusCounts = useMemo(() => {
    const counts: Record<string, number> = {}
    for (const lot of lots) counts[lot.status] = (counts[lot.status] ?? 0) + 1
    return counts
  }, [lots])

  const focusLotOnMap = useCallback(
    (lot: GisLotObject) => {
      setFocusedId(lot.id)
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev)
        if (developmentId) next.set('development', developmentId)
        next.set('lot', lot.id)
        return next
      })
      if (lot.centroid_wgs84) {
        mapHandleRef.current?.focusLot(lot.centroid_wgs84)
      }
    },
    [developmentId, setFocusedId, setSearchParams],
  )

  const openLotDetails = useCallback(
    (lot: GisLotObject) => {
      const returnPath = `/map?development=${developmentId}${lot.id ? `&lot=${lot.id}` : ''}`
      navigate(`/lots/${lot.id}`, { state: { fromMap: returnPath } })
    },
    [developmentId, navigate],
  )

  const handleLotClick = (lot: GisLotObject, multi: boolean) => {
    if (measureMode !== 'off' || drawMode !== 'off') return
    if (multi) {
      toggle(lot.id, true)
      setShowSidePanel(true)
      focusLotOnMap(lot)
      return
    }
    focusLotOnMap(lot)
    if (canViewLots) {
      openLotDetails(lot)
      return
    }
    setShowSidePanel(true)
  }

  const handleQuickLotSearch = useCallback(async () => {
    const term = lotSearch.trim()
    if (!term || !developmentId) return

    const local = lots.find(
      (lot) =>
        lot.lot_number.toLowerCase() === term.toLowerCase() ||
        lot.lot_number.toLowerCase().includes(term.toLowerCase()) ||
        lot.code?.toLowerCase().includes(term.toLowerCase()),
    )
    if (local) {
      focusLotOnMap(local)
      notify.success(`Lote ${local.lot_number} localizado`)
      return
    }

    const result = await gisService.search(developmentId, { code: term })
    const first = result.items[0]
    if (first) {
      focusLotOnMap(first)
      notify.success(`Lote ${first.lot_number} localizado`)
      return
    }
    notify.error('Lote não encontrado neste empreendimento')
  }, [developmentId, focusLotOnMap, lotSearch, lots])

  const handleSearch = async () => {
    if (!developmentId) return
    const result = await gisService.search(developmentId, filters)
    const ids = new Set(result.items.map((item) => item.id))
    setSearchResultIds(ids)
    const first = result.items[0]
    if (first) focusLotOnMap(first)
  }

  const handleLayerToggle = (layerId: string, visible: boolean) => {
    setLayers((prev) => {
      const base = prev.length ? prev : mapData?.layers ?? []
      return base.map((layer) => (layer.id === layerId ? { ...layer, visible } : layer))
    })
  }

  const handleStatusToggle = (status: string, visible: boolean) => {
    setVisibleStatuses((prev) => {
      const next = new Set(prev)
      if (visible) next.add(status)
      else next.delete(status)
      return next
    })
  }

  if (!developmentId) {
    return (
      <div className={className}>
        {showDevelopmentSelector && (
          <DevelopmentSelector
            developments={developments?.items ?? []}
            value=""
            onChange={(id) => setSearchParams({ development: id })}
          />
        )}
        <EmptyState
          title="Seleccione um empreendimento"
          description="Escolha um empreendimento para visualizar o mapa operacional integrado ao módulo Lotes."
          compact
        />
      </div>
    )
  }

  return (
    <div className={className ?? 'flex min-h-0 flex-1 flex-col gap-4'}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        {showDevelopmentSelector && (
          <DevelopmentSelector
            developments={developments?.items ?? []}
            value={developmentId}
            onChange={(id) => {
              setSearchParams({ development: id })
              clear()
              setSearchResultIds(null)
            }}
          />
        )}
        <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
          {mapData && (
            <span>
              {mapData.development_name} — {mapData.lots_with_geometry}/{mapData.lots_total} com
              polígono · actualização a cada {GIS_MAP_POLL_MS / 1000}s
            </span>
          )}
        </div>
      </div>

      {isLoading ? (
        <MapSkeleton className="min-h-[480px]" />
      ) : (
        <div className="flex min-h-0 flex-1 flex-col gap-4">
          {mapData && (
            <MapDevelopmentStats
              developmentId={developmentId}
              developmentName={mapData.development_name}
              lots={lots}
              lotsWithGeometry={mapData.lots_with_geometry}
              lotsTotal={mapData.lots_total}
            />
          )}
          {mapData && needsImport && (
            <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm">
              <strong>Cobertura GIS:</strong> {mapData.lots_with_geometry}/{mapData.lots_total}{' '}
              lotes com polígono em PostgreSQL.
              <Can permission={PERMISSIONS.LOTS_UPDATE}>
                <Button variant="link" className="h-auto p-0 pl-1" onClick={openImportWizard}>
                  Importar parcelamento
                </Button>
              </Can>
            </div>
          )}
          <div className="grid min-h-0 flex-1 gap-4 lg:grid-cols-[240px_1fr_340px]">
            <aside className="flex flex-col gap-3 overflow-y-auto">
              <SearchPanel
                filters={filters}
                onChange={setFilters}
                onSearch={() => void handleSearch()}
                developmentName={mapData?.development_name}
              />
              <LayerManager layers={displayLayers} onToggle={handleLayerToggle} />
              <MapStatusLayers
                visibleStatuses={visibleStatuses}
                counts={statusCounts}
                onToggle={handleStatusToggle}
              />
              <MapLegend theme={mapData?.theme ?? []} counts={statusCounts} />
            </aside>

            <main className="relative flex min-h-0 flex-col gap-2">
              <GoogleMapToolbar
                mapType={mapType}
                zoom={mapZoom}
                selectionCount={selectionCount}
                lotSearch={lotSearch}
                onLotSearchChange={setLotSearch}
                onLotSearch={() => void handleQuickLotSearch()}
                onMapTypeChange={setMapType}
                onZoomIn={() => mapHandleRef.current?.zoomIn()}
                onZoomOut={() => mapHandleRef.current?.zoomOut()}
                onReset={() => mapHandleRef.current?.resetView()}
                onFit={() => mapHandleRef.current?.fitBounds()}
                onFullscreen={() => mapHandleRef.current?.enterFullscreen()}
              />
              <MapMeasureControls mode={measureMode} onModeChange={setMeasureMode} />
              <MapDrawControls
                mode={drawMode}
                onModeChange={(mode) => {
                  setDrawMode(mode)
                  if (mode !== 'off') setMeasureMode('off')
                }}
                enabled={canManageGeometry}
              />
              <div className="min-h-0 flex-1">
                <GoogleMapCanvas
                  lots={lots}
                  boundsWgs84={mapData?.bounds_wgs84 ?? null}
                  mapCenter={mapData?.map_center ?? null}
                  theme={mapData?.theme ?? []}
                  layers={displayLayers}
                  mapType={mapType}
                  selectedIds={selectedIds}
                  highlightedIds={searchResultIds ?? undefined}
                  focusedId={focusedId}
                  visibleStatuses={visibleStatuses}
                  measureMode={measureMode}
                  drawMode={drawMode}
                  onLotClick={handleLotClick}
                  onZoomChange={setMapZoom}
                  mapRef={mapHandleRef}
                  lotsTotal={mapData?.lots_total ?? 0}
                  lotsWithGeometry={mapData?.lots_with_geometry ?? 0}
                  canImport={canManageGeometry && (importRequired || needsImport)}
                  onImportClick={openImportWizard}
                />
              </div>
            </main>

            <aside className="min-h-0 overflow-hidden rounded-lg border">
              <LotMapSidePanel
                lot={focusedId ? lotsById.get(focusedId) ?? null : null}
                dossier={showSidePanel && focusedId ? dossier ?? null : null}
                loading={showSidePanel && dossierLoading && !!focusedId}
                onClose={() => {
                  clear()
                  setShowSidePanel(false)
                }}
              />
            </aside>
          </div>
        </div>
      )}

      <MapGeoJsonImportDialog
        open={importOpen}
        onOpenChange={closeImportWizard}
        developmentId={developmentId}
        developmentName={mapData?.development_name}
        lotsTotal={mapData?.lots_total}
        lotsWithGeometry={mapData?.lots_with_geometry}
        required={importRequired}
      />
    </div>
  )
}

function DevelopmentSelector({
  developments,
  value,
  onChange,
}: {
  developments: Array<{ id: string; name: string }>
  value: string
  onChange: (id: string) => void
}) {
  return (
    <Select value={value || undefined} onValueChange={onChange}>
      <SelectTrigger className="w-[280px]">
        <SelectValue placeholder="Seleccionar empreendimento…" />
      </SelectTrigger>
      <SelectContent>
        {developments.map((development) => (
          <SelectItem key={development.id} value={development.id}>
            {development.name}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}
