import { Layers, Maximize2, Minus, Plus, RotateCcw, Search } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import type { GoogleMapTypeId } from '@/modules/gis/config/maps'
import { MAP_TYPE_OPTIONS } from '@/modules/gis/config/maps'

interface GoogleMapToolbarProps {
  mapType: GoogleMapTypeId
  zoom: number
  selectionCount: number
  lotSearch: string
  onLotSearchChange: (value: string) => void
  onLotSearch: () => void
  onMapTypeChange: (type: GoogleMapTypeId) => void
  onZoomIn: () => void
  onZoomOut: () => void
  onReset: () => void
  onFit: () => void
  onFullscreen: () => void
}

export function GoogleMapToolbar({
  mapType,
  zoom,
  selectionCount,
  lotSearch,
  onLotSearchChange,
  onLotSearch,
  onMapTypeChange,
  onZoomIn,
  onZoomOut,
  onReset,
  onFit,
  onFullscreen,
}: GoogleMapToolbarProps) {
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-lg border bg-background/95 p-2 shadow-sm backdrop-blur">
      <div className="flex min-w-[200px] flex-1 items-center gap-2 sm:max-w-xs">
        <Search className="h-4 w-4 shrink-0 text-muted-foreground" />
        <Input
          placeholder="Nº do lote…"
          value={lotSearch}
          onChange={(e) => onLotSearchChange(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && onLotSearch()}
          className="h-9"
        />
        <Button type="button" size="sm" variant="secondary" onClick={onLotSearch}>
          Ir
        </Button>
      </div>

      <Button type="button" variant="outline" size="icon" onClick={onZoomIn} title="Zoom +">
        <Plus className="h-4 w-4" />
      </Button>
      <Button type="button" variant="outline" size="icon" onClick={onZoomOut} title="Zoom -">
        <Minus className="h-4 w-4" />
      </Button>
      <Button type="button" variant="outline" size="icon" onClick={onReset} title="Repor vista">
        <RotateCcw className="h-4 w-4" />
      </Button>
      <Button type="button" variant="outline" size="icon" onClick={onFit} title="Ajustar aos lotes">
        <Maximize2 className="h-4 w-4" />
      </Button>
      <Button type="button" variant="outline" size="icon" onClick={onFullscreen} title="Ecrã inteiro">
        <Maximize2 className="h-4 w-4 rotate-45" />
      </Button>

      <Select value={mapType} onValueChange={(v) => onMapTypeChange(v as GoogleMapTypeId)}>
        <SelectTrigger className="h-9 w-[130px]">
          <Layers className="mr-2 h-4 w-4 shrink-0" />
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {MAP_TYPE_OPTIONS.map((option) => (
            <SelectItem key={option.id} value={option.id}>
              {option.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>

      <span className="px-2 text-xs text-muted-foreground">
        Zoom {Math.round(zoom)}
        {selectionCount > 0 && ` · ${selectionCount} seleccionado(s)`}
      </span>
    </div>
  )
}
