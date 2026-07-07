import type { GisLotObject, GisStatusThemeItem } from '@/modules/gis/types/gis'
import { themeForStatus } from '@/modules/gis/theme/status-theme'
import { polygonToPoints } from '@/modules/gis/utils/geometry'
import { cn } from '@/lib/utils'

interface LotPolygonProps {
  lot: GisLotObject
  theme: GisStatusThemeItem[]
  selected?: boolean
  dimmed?: boolean
  showLabel?: boolean
  onClick?: (lot: GisLotObject, multi: boolean) => void
}

export function LotPolygon({
  lot,
  theme,
  selected,
  dimmed,
  showLabel,
  onClick,
}: LotPolygonProps) {
  if (!lot.polygon?.coordinates?.[0]) return null

  const ring = lot.polygon.coordinates[0]
  const colors = themeForStatus(lot.status, theme)
  const label = lot.code ?? lot.lot_number
  const cx = lot.centroid?.[0] ?? ring[0][0]
  const cy = lot.centroid?.[1] ?? ring[0][1]

  return (
    <g
      className={cn('cursor-pointer transition-opacity', dimmed && 'opacity-25')}
      onClick={(e) => {
        e.stopPropagation()
        onClick?.(lot, e.shiftKey)
      }}
    >
      <polygon
        points={polygonToPoints(ring)}
        fill={colors.fill}
        fillOpacity={colors.fillOpacity}
        stroke={selected ? '#0f172a' : colors.stroke}
        strokeWidth={selected ? 2.5 : 1.2}
        vectorEffect="non-scaling-stroke"
      />
      {showLabel && (
        <text
          x={cx}
          y={cy}
          textAnchor="middle"
          dominantBaseline="middle"
          className="pointer-events-none select-none fill-foreground text-[8px] font-medium"
          style={{ fontSize: 'calc(8px / var(--gis-scale, 1))' }}
        >
          {label}
        </text>
      )}
    </g>
  )
}
