import { Maximize2, Minus, Plus, RotateCcw } from 'lucide-react'
import { Button } from '@/components/ui/button'

interface MapToolbarProps {
  scale: number
  selectionCount: number
  onZoomIn: () => void
  onZoomOut: () => void
  onReset: () => void
  onFit?: () => void
}

export function MapToolbar({
  scale,
  selectionCount,
  onZoomIn,
  onZoomOut,
  onReset,
  onFit,
}: MapToolbarProps) {
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-lg border bg-background/95 p-2 shadow-sm backdrop-blur">
      <Button type="button" variant="outline" size="icon" onClick={onZoomIn} title="Zoom +">
        <Plus className="h-4 w-4" />
      </Button>
      <Button type="button" variant="outline" size="icon" onClick={onZoomOut} title="Zoom -">
        <Minus className="h-4 w-4" />
      </Button>
      <Button type="button" variant="outline" size="icon" onClick={onReset} title="Repor">
        <RotateCcw className="h-4 w-4" />
      </Button>
      {onFit && (
        <Button type="button" variant="outline" size="icon" onClick={onFit} title="Ajustar">
          <Maximize2 className="h-4 w-4" />
        </Button>
      )}
      <span className="px-2 text-xs text-muted-foreground">
        {Math.round(scale * 100)}%
        {selectionCount > 0 && ` · ${selectionCount} seleccionado(s)`}
      </span>
    </div>
  )
}
