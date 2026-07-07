import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { PageHeader } from '@/components/common/PageHeader'
import { MapCanvas } from '@/modules/gis/components/MapCanvas'
import { MapLegend } from '@/modules/gis/components/MapLegend'
import { MapToolbar } from '@/modules/gis/components/MapToolbar'
import { LayerManager } from '@/modules/gis/components/LayerManager'
import { SearchPanel } from '@/modules/gis/components/SearchPanel'
import { LotDetailsDrawer } from '@/modules/gis/components/LotDetailsDrawer'
import { useMapViewport } from '@/modules/gis/hooks/useMapViewport'
import { useMapSelection } from '@/modules/gis/hooks/useMapSelection'
import { gisService } from '@/modules/gis/services/gis'
import type { GisLayerState, GisLotObject, GisSearchFilters } from '@/modules/gis/types/gis'
import { developmentService } from '@/services/resources'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'

export function MapPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const developmentId = searchParams.get('development') ?? ''

  const [layers, setLayers] = useState<GisLayerState[]>([])
  const [filters, setFilters] = useState<GisSearchFilters>({})
  const [searchResultIds, setSearchResultIds] = useState<Set<string> | null>(null)

  const { viewport, zoom, pan, reset, setIsPanning } = useMapViewport()
  const { selectedIds, focusedId, toggle, clear, selectionCount } = useMapSelection()

  const { data: developments } = useQuery({
    queryKey: ['developments', 'map'],
    queryFn: () => developmentService.list({ limit: 200 }),
  })

  const { data: mapData, isLoading } = useQuery({
    queryKey: ['gis', 'map', developmentId],
    queryFn: () => gisService.getMap(developmentId),
    enabled: !!developmentId,
  })

  const { data: dossier, isLoading: dossierLoading } = useQuery({
    queryKey: ['gis', 'dossier', focusedId],
    queryFn: () => gisService.getDossier(focusedId!),
    enabled: !!focusedId,
  })

  const displayLayers = layers.length ? layers : mapData?.layers ?? []
  const lots = mapData?.lots ?? []

  const statusCounts = useMemo(() => {
    const counts: Record<string, number> = {}
    for (const lot of lots) {
      counts[lot.status] = (counts[lot.status] ?? 0) + 1
    }
    return counts
  }, [lots])

  const handleLotClick = (lot: GisLotObject, multi: boolean) => {
    toggle(lot.id, multi)
  }

  const handleSearch = async () => {
    if (!developmentId) return
    const result = await gisService.search(developmentId, filters)
    setSearchResultIds(new Set(result.items.map((i) => i.id)))
  }

  const handleLayerToggle = (layerId: string, visible: boolean) => {
    setLayers((prev) => {
      const base = prev.length ? prev : mapData?.layers ?? []
      return base.map((l) => (l.id === layerId ? { ...l, visible } : l))
    })
  }

  return (
    <div className="flex h-[calc(100vh-4rem)] flex-col gap-4">
      <PageHeader
        title="Mapa GIS"
        description={
          mapData
            ? `${mapData.development_name} — ${mapData.lots_with_geometry}/${mapData.lots_total} lotes com geometria`
            : 'Parcelamento imobiliário interactivo'
        }
        actions={
          <Select
            value={developmentId || undefined}
            onValueChange={(id) => setSearchParams({ development: id })}
          >
            <SelectTrigger className="w-[280px]">
              <SelectValue placeholder="Seleccionar empreendimento…" />
            </SelectTrigger>
            <SelectContent>
              {developments?.items.map((d) => (
                <SelectItem key={d.id} value={d.id}>
                  {d.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        }
      />

      {!developmentId ? (
        <p className="text-sm text-muted-foreground">
          Seleccione um empreendimento para visualizar o mapa (ex.: Vila Cumbula).
        </p>
      ) : isLoading ? (
        <p className="text-sm text-muted-foreground">A carregar mapa…</p>
      ) : (
        <div className="grid min-h-0 flex-1 gap-4 lg:grid-cols-[240px_1fr_320px]">
          <aside className="flex flex-col gap-3 overflow-y-auto">
            <SearchPanel
              filters={filters}
              onChange={setFilters}
              onSearch={() => void handleSearch()}
            />
            <LayerManager layers={displayLayers} onToggle={handleLayerToggle} />
            <MapLegend theme={mapData?.theme ?? []} counts={statusCounts} />
          </aside>

          <main className="relative flex min-h-0 flex-col gap-2">
            <MapToolbar
              scale={viewport.scale}
              selectionCount={selectionCount}
              onZoomIn={() => zoom(0.15)}
              onZoomOut={() => zoom(-0.15)}
              onReset={reset}
            />
            <div className="min-h-0 flex-1">
              <MapCanvas
                lots={lots}
                bounds={mapData?.bounds ?? null}
                theme={mapData?.theme ?? []}
                layers={displayLayers}
                viewport={viewport}
                selectedIds={selectedIds}
                highlightedIds={searchResultIds ?? undefined}
                onLotClick={handleLotClick}
                onPan={pan}
                onZoom={zoom}
                setIsPanning={setIsPanning}
              />
            </div>
            {selectionCount > 1 && (
              <button
                type="button"
                className="text-xs text-primary underline"
                onClick={clear}
              >
                Limpar selecção ({selectionCount})
              </button>
            )}
          </main>

          <aside className="min-h-0 overflow-hidden rounded-lg border">
            <LotDetailsDrawer
              dossier={focusedId ? dossier ?? null : null}
              loading={dossierLoading && !!focusedId}
              onClose={clear}
            />
          </aside>
        </div>
      )}
    </div>
  )
}
