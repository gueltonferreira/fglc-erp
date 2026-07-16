import { Checkbox } from '@/components/ui/checkbox'
import { Label } from '@/components/ui/label'
import { GIS_STATUS_LABELS, OFFICIAL_GIS_COLORS, GIS_FILTER_STATUSES } from '@/modules/gis/theme/status-theme'

interface MapStatusLayersProps {
  visibleStatuses: Set<string>
  counts?: Record<string, number>
  onToggle: (status: string, visible: boolean) => void
}

export function MapStatusLayers({ visibleStatuses, counts, onToggle }: MapStatusLayersProps) {
  return (
    <div className="rounded-lg border bg-background/95 p-3 shadow-sm backdrop-blur">
      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
        Estados no mapa
      </p>
      <ul className="space-y-2">
        {GIS_FILTER_STATUSES.map((status) => (
          <li key={status} className="flex items-center gap-2">
            <Checkbox
              id={`status-layer-${status}`}
              checked={visibleStatuses.has(status)}
              onCheckedChange={(checked) => onToggle(status, checked === true)}
            />
            <span
              className="h-2.5 w-2.5 shrink-0 rounded-sm border"
              style={{
                backgroundColor: OFFICIAL_GIS_COLORS[status] ?? '#94a3b8',
              }}
            />
            <Label htmlFor={`status-layer-${status}`} className="flex-1 text-sm font-normal">
              {GIS_STATUS_LABELS[status] ?? status}
            </Label>
            {counts?.[status] != null && (
              <span className="text-xs text-muted-foreground">{counts[status]}</span>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}
