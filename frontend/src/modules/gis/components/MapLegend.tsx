import type { GisStatusThemeItem } from '@/modules/gis/types/gis'
import { GIS_STATUS_LABELS } from '@/modules/gis/theme/status-theme'

interface MapLegendProps {
  theme: GisStatusThemeItem[]
  counts?: Record<string, number>
}

export function MapLegend({ theme, counts }: MapLegendProps) {
  const items = theme.length
    ? theme
    : Object.entries(GIS_STATUS_LABELS).map(([status, label]) => ({
        status,
        label,
        stroke: '#64748b',
        fill: '#94a3b8',
        fill_opacity: '0.5',
      }))

  return (
    <div className="rounded-lg border bg-background/95 p-3 shadow-sm backdrop-blur">
      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
        Legenda
      </p>
      <ul className="space-y-1.5">
        {items.map((item) => (
          <li key={item.status} className="flex items-center gap-2 text-sm">
            <span
              className="h-3 w-3 shrink-0 rounded-sm border"
              style={{
                backgroundColor: item.fill,
                borderColor: item.stroke,
                opacity: Number.parseFloat(item.fill_opacity || '0.5') + 0.3,
              }}
            />
            <span className="flex-1">{item.label}</span>
            {counts?.[item.status] != null && (
              <span className="text-xs text-muted-foreground">{counts[item.status]}</span>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}
