import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import { cn } from '@/lib/utils'
import { useAuth } from '@/contexts/AuthContext'
import {
  countValidated,
  downloadAuditJson,
  loadAuditStore,
  saveAuditStore,
  upsertReview,
  type AuditLotCatalogEntry,
  type AuditReview,
} from '@/lib/cartography-audit'
import {
  CARTOGRAPHY_BASE,
  georefToSvgMatrix,
  type CartographyManifest,
  type GeorefPayload,
  type LotsCatalogPayload,
  VALIDATION_LAYER_LABELS,
  type ValidationLayerId,
} from '@/types/cartography'
import { CartographyAuditPanel } from '@/components/cartography/CartographyAuditPanel'
import { ZoomIn, ZoomOut, RotateCcw, Search } from 'lucide-react'

const LAYER_IDS = Object.keys(VALIDATION_LAYER_LABELS) as ValidationLayerId[]
const TOTAL_LOTS = 759

interface CartographyValidationViewerProps {
  className?: string
}

export function CartographyValidationViewer({ className }: CartographyValidationViewerProps) {
  const { user } = useAuth()
  const containerRef = useRef<HTMLDivElement>(null)
  const svgHostRef = useRef<HTMLDivElement>(null)

  const [manifest, setManifest] = useState<CartographyManifest | null>(null)
  const [georef, setGeoref] = useState<GeorefPayload | null>(null)
  const [catalog, setCatalog] = useState<AuditLotCatalogEntry[]>([])
  const [auditStore, setAuditStore] = useState(loadAuditStore)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const [vectorOpacity, setVectorOpacity] = useState(60)
  const [layers, setLayers] = useState<Record<ValidationLayerId, boolean>>({
    limites: true,
    ruas: true,
    lotes: true,
    'areas-irregulares': true,
  })
  const [zoom, setZoom] = useState(1)
  const [pan, setPan] = useState({ x: 0, y: 0 })
  const [dragging, setDragging] = useState(false)
  const dragOrigin = useRef({ x: 0, y: 0, panX: 0, panY: 0 })

  const [selectedLot, setSelectedLot] = useState<AuditLotCatalogEntry | null>(null)
  const [searchInput, setSearchInput] = useState('')
  const [labelPreview, setLabelPreview] = useState<string | null>(null)
  const [imgSize, setImgSize] = useState<[number, number]>([6936, 4776])

  const lotByNumber = useMemo(() => {
    const map = new Map<number, AuditLotCatalogEntry>()
    catalog.forEach((l) => map.set(l.lot, l))
    return map
  }, [catalog])

  const validatedCount = countValidated(auditStore)
  const pendingCount = TOTAL_LOTS - validatedCount

  const reviewer = user?.email ?? user?.full_name ?? 'revisor'

  useEffect(() => {
    let cancelled = false
    async function load() {
      try {
        const [manifestRes, catalogRes, georefRes] = await Promise.all([
          fetch(`${CARTOGRAPHY_BASE}/manifest.json`),
          fetch(`${CARTOGRAPHY_BASE}/lots-catalog.json`),
          fetch(`${CARTOGRAPHY_BASE}/georef.json`),
        ])
        if (!manifestRes.ok || !catalogRes.ok || !georefRes.ok) {
          throw new Error(
            'Assets em falta. Execute build_audit_catalog.py e export_validation_assets.py.'
          )
        }
        const manifestJson = (await manifestRes.json()) as CartographyManifest
        const catalogJson = (await catalogRes.json()) as LotsCatalogPayload
        const georefJson = (await georefRes.json()) as GeorefPayload
        if (cancelled) return
        setManifest(manifestJson)
        setGeoref(georefJson)
        setCatalog(catalogJson.lots)
        setImgSize(manifestJson.image_size)
        setAuditStore(loadAuditStore())
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : 'Erro ao carregar')
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    void load()
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    async function loadSvg() {
      if (!svgHostRef.current || !georef) return
      const res = await fetch(`${CARTOGRAPHY_BASE}/planta.svg`)
      if (!res.ok) return
      const text = await res.text()
      if (cancelled || !svgHostRef.current) return
      const inner = text
        .replace(/<\?xml[^?]*\?>/, '')
        .replace(/<svg[^>]*>/, '')
        .replace(/<\/svg>\s*$/, '')
      const matrix = georefToSvgMatrix(georef)
      svgHostRef.current.innerHTML = `
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${imgSize[0]} ${imgSize[1]}" width="100%" height="100%">
          <g transform="${matrix}">${inner}</g>
        </svg>`
    }
    if (!loading && !error && georef) void loadSvg()
    return () => {
      cancelled = true
    }
  }, [loading, error, georef, imgSize])

  useEffect(() => {
    const host = svgHostRef.current
    if (!host) return
    LAYER_IDS.forEach((id) => {
      const group = host.querySelector(`#${id}`)
      if (group instanceof HTMLElement) {
        group.style.display = layers[id] ? 'inline' : 'none'
      }
    })
  }, [layers, loading, error])

  const focusOnLot = useCallback((lot: AuditLotCatalogEntry) => {
    const el = containerRef.current
    if (!el) return
    const rect = el.getBoundingClientRect()
    const [cx, cy] = lot.centroid_px
    const [x0, y0, x1, y1] = lot.bbox_px
    const pad = 60
    const bw = x1 - x0 + pad * 2
    const bh = y1 - y0 + pad * 2
    const z = Math.min(12, Math.max(1.5, Math.min(rect.width / bw, rect.height / bh)))
    setZoom(z)
    setPan({ x: rect.width / 2 - cx * z, y: rect.height / 2 - cy * z })
  }, [])

  const selectLot = useCallback(
    (lot: AuditLotCatalogEntry | null) => {
      setSelectedLot(lot)
      setLabelPreview(null)
      if (!lot) return
      setSearchInput(String(lot.lot))
      focusOnLot(lot)
      const [lx0, ly0, lx1, ly1] = [
        Math.round((lot.bbox_px[0] + lot.bbox_px[2]) / 2 - (lot.bbox_px[2] - lot.bbox_px[0]) / 6),
        Math.round((lot.bbox_px[1] + lot.bbox_px[3]) / 2 - (lot.bbox_px[3] - lot.bbox_px[1]) / 6),
        Math.round((lot.bbox_px[0] + lot.bbox_px[2]) / 2 + (lot.bbox_px[2] - lot.bbox_px[0]) / 6),
        Math.round((lot.bbox_px[1] + lot.bbox_px[3]) / 2 + (lot.bbox_px[3] - lot.bbox_px[1]) / 6),
      ] as [number, number, number, number]
      const img = new Image()
      img.crossOrigin = 'anonymous'
      img.onload = () => {
        const canvas = document.createElement('canvas')
        const w = Math.max(1, lx1 - lx0)
        const h = Math.max(1, ly1 - ly0)
        canvas.width = w * 5
        canvas.height = h * 5
        const ctx = canvas.getContext('2d')
        if (!ctx) return
        ctx.imageSmoothingEnabled = false
        ctx.fillStyle = '#fff'
        ctx.fillRect(0, 0, canvas.width, canvas.height)
        ctx.drawImage(img, lx0, ly0, w, h, 0, 0, canvas.width, canvas.height)
        setLabelPreview(canvas.toDataURL('image/png'))
      }
      img.src = `${CARTOGRAPHY_BASE}/raster.png`
    },
    [focusOnLot]
  )

  const goToLotNumber = useCallback(
    (num: number) => {
      const lot = lotByNumber.get(num)
      if (lot) selectLot(lot)
    },
    [lotByNumber, selectLot]
  )

  const handleSearch = () => {
    const num = parseInt(searchInput.trim(), 10)
    if (num >= 1 && num <= TOTAL_LOTS) goToLotNumber(num)
  }

  const handlePrev = () => {
    const current = selectedLot?.lot ?? 1
    goToLotNumber(Math.max(1, current - 1))
  }

  const handleNext = () => {
    const current = selectedLot?.lot ?? 0
    goToLotNumber(Math.min(TOTAL_LOTS, current + 1))
  }

  const handleConfirm = (review: AuditReview) => {
    const next = upsertReview(auditStore, review)
    setAuditStore(next)
    saveAuditStore(next)
  }

  const viewTransform = useMemo(
    () => `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
    [pan.x, pan.y, zoom]
  )

  const screenToImage = useCallback(
    (clientX: number, clientY: number) => {
      const el = containerRef.current
      if (!el) return null
      const rect = el.getBoundingClientRect()
      const x = (clientX - rect.left - pan.x) / zoom
      const y = (clientY - rect.top - pan.y) / zoom
      return { x, y }
    },
    [pan.x, pan.y, zoom]
  )

  const handlePointerDown = (e: React.PointerEvent) => {
    if (e.button !== 0) return
    setDragging(true)
    dragOrigin.current = { x: e.clientX, y: e.clientY, panX: pan.x, panY: pan.y }
    ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
  }

  const handlePointerMove = (e: React.PointerEvent) => {
    if (!dragging) return
    setPan({
      x: dragOrigin.current.panX + (e.clientX - dragOrigin.current.x),
      y: dragOrigin.current.panY + (e.clientY - dragOrigin.current.y),
    })
  }

  const handlePointerUp = (e: React.PointerEvent) => {
    if (!dragging) return
    const moved =
      Math.abs(e.clientX - dragOrigin.current.x) > 4 ||
      Math.abs(e.clientY - dragOrigin.current.y) > 4
    setDragging(false)
    if (!moved) {
      const pt = screenToImage(e.clientX, e.clientY)
      if (!pt) return
      const hit = catalog.find((lot) => {
        const [x0, y0, x1, y1] = lot.bbox_px
        return pt.x >= x0 && pt.x <= x1 && pt.y >= y0 && pt.y <= y1
      })
      if (hit) selectLot(hit)
    }
  }

  const handleWheel = (e: React.WheelEvent) => {
    e.preventDefault()
    const delta = e.deltaY > 0 ? 0.9 : 1.1
    const next = Math.min(12, Math.max(0.2, zoom * delta))
    const pt = screenToImage(e.clientX, e.clientY)
    if (pt && containerRef.current) {
      const rect = containerRef.current.getBoundingClientRect()
      setPan({
        x: e.clientX - rect.left - pt.x * next,
        y: e.clientY - rect.top - pt.y * next,
      })
    }
    setZoom(next)
  }

  if (loading) {
    return (
      <div className={cn('flex h-full items-center justify-center text-sm text-muted-foreground', className)}>
        A carregar planta…
      </div>
    )
  }

  if (error) {
    return (
      <div className={cn('flex h-full items-center justify-center p-6 text-sm text-destructive', className)}>
        {error}
      </div>
    )
  }

  return (
    <div className={cn('flex h-full min-h-0 gap-3', className)}>
      <Card className="w-64 shrink-0 overflow-y-auto">
        <CardHeader className="pb-2">
          <CardTitle className="text-base">Auditoria Fase 1.5</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="rounded-lg border bg-muted/30 p-3 text-sm">
            <div className="font-medium">{TOTAL_LOTS} lotes</div>
            <div className="text-green-700">{validatedCount} validados</div>
            <div className="text-amber-700">{pendingCount} pendentes</div>
          </div>

          <div className="space-y-2">
            <Label htmlFor="lot-search">Pesquisar lote</Label>
            <div className="flex gap-2">
              <Input
                id="lot-search"
                type="number"
                min={1}
                max={TOTAL_LOTS}
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
                placeholder="ex: 235"
              />
              <Button type="button" size="icon" variant="outline" onClick={handleSearch} aria-label="Pesquisar">
                <Search className="h-4 w-4" />
              </Button>
            </div>
          </div>

          <div className="space-y-2">
            <Label htmlFor="opacity">Transparência ({vectorOpacity}%)</Label>
            <input
              id="opacity"
              type="range"
              min={0}
              max={100}
              value={vectorOpacity}
              onChange={(e) => setVectorOpacity(Number(e.target.value))}
              className="w-full accent-primary"
            />
          </div>

          <div className="space-y-2">
            <Label>Camadas</Label>
            {LAYER_IDS.map((id) => (
              <div key={id} className="flex items-center justify-between gap-2">
                <span className="text-xs">{VALIDATION_LAYER_LABELS[id]}</span>
                <Switch
                  checked={layers[id]}
                  onCheckedChange={(checked) => setLayers((prev) => ({ ...prev, [id]: checked }))}
                />
              </div>
            ))}
          </div>

          <div className="flex flex-wrap gap-1">
            <Button type="button" size="sm" variant="outline" onClick={() => setZoom((z) => Math.min(12, z * 1.2))}>
              <ZoomIn className="h-4 w-4" />
            </Button>
            <Button type="button" size="sm" variant="outline" onClick={() => setZoom((z) => Math.max(0.2, z / 1.2))}>
              <ZoomOut className="h-4 w-4" />
            </Button>
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => {
                setZoom(1)
                setPan({ x: 0, y: 0 })
              }}
            >
              <RotateCcw className="h-4 w-4" />
            </Button>
          </div>

          {manifest && (
            <p className="text-xs text-muted-foreground">{manifest.development} · EPSG:32737</p>
          )}
        </CardContent>
      </Card>

      <div
        ref={containerRef}
        className="relative min-w-0 flex-1 cursor-grab overflow-hidden rounded-xl border bg-[#f8fafc] active:cursor-grabbing"
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerLeave={handlePointerUp}
        onWheel={handleWheel}
      >
        <div
          className="absolute left-0 top-0 origin-top-left"
          style={{ width: imgSize[0], height: imgSize[1], transform: viewTransform }}
        >
          <img
            src={`${CARTOGRAPHY_BASE}/raster.png`}
            alt="Planta PDF"
            width={imgSize[0]}
            height={imgSize[1]}
            className="pointer-events-none block select-none"
            draggable={false}
          />
          <div
            ref={svgHostRef}
            className="pointer-events-none absolute inset-0"
            style={{ opacity: vectorOpacity / 100 }}
          />
          {selectedLot && (
            <svg
              className="pointer-events-none absolute inset-0"
              viewBox={`0 0 ${imgSize[0]} ${imgSize[1]}`}
              width={imgSize[0]}
              height={imgSize[1]}
            >
              <rect
                x={selectedLot.bbox_px[0]}
                y={selectedLot.bbox_px[1]}
                width={selectedLot.bbox_px[2] - selectedLot.bbox_px[0]}
                height={selectedLot.bbox_px[3] - selectedLot.bbox_px[1]}
                fill="rgba(37,99,235,0.15)"
                stroke="#2563eb"
                strokeWidth={3}
              />
            </svg>
          )}
        </div>
      </div>

      <CartographyAuditPanel
        lot={selectedLot}
        auditStore={auditStore}
        reviewer={reviewer}
        labelPreview={labelPreview}
        onConfirm={handleConfirm}
        onPrev={handlePrev}
        onNext={handleNext}
        onExport={() => downloadAuditJson(auditStore)}
      />
    </div>
  )
}
