import { Checkbox } from '@/components/ui/checkbox'
import { Label } from '@/components/ui/label'
import type { GisLayerState } from '@/modules/gis/types/gis'

interface LayerManagerProps {
  layers: GisLayerState[]
  onToggle: (layerId: string, visible: boolean) => void
}

export function LayerManager({ layers, onToggle }: LayerManagerProps) {
  return (
    <div className="rounded-lg border bg-background/95 p-3 shadow-sm backdrop-blur">
      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
        Camadas
      </p>
      <ul className="space-y-2">
        {layers.map((layer) => (
          <li key={layer.id} className="flex items-center gap-2">
            <Checkbox
              id={`layer-${layer.id}`}
              checked={layer.visible}
              onCheckedChange={(checked) => onToggle(layer.id, checked === true)}
            />
            <Label htmlFor={`layer-${layer.id}`} className="text-sm font-normal">
              {layer.label}
            </Label>
          </li>
        ))}
      </ul>
    </div>
  )
}
