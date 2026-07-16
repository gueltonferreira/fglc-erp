export interface ChartDatum {
  label: string
  value: number
  color?: string
}

const DEFAULT_COLORS = [
  'hsl(var(--primary))',
  'hsl(142 45% 45%)',
  'hsl(38 92% 50%)',
  'hsl(0 72% 51%)',
  'hsl(220 9% 46%)',
  'hsl(262 52% 47%)',
]

interface BarChartProps {
  data: ChartDatum[]
  height?: number
  valueFormatter?: (value: number) => string
}

export function BarChart({ data, height = 220, valueFormatter }: BarChartProps) {
  if (!data.length) {
    return (
      <div className="flex items-center justify-center text-sm text-muted-foreground" style={{ height }}>
        Sem dados
      </div>
    )
  }

  const max = Math.max(...data.map((d) => d.value), 1)

  return (
    <div className="flex h-full items-end gap-2" style={{ minHeight: height }}>
      {data.map((item, index) => {
        const pct = Math.max((item.value / max) * 100, item.value > 0 ? 8 : 0)
        const color = item.color ?? DEFAULT_COLORS[index % DEFAULT_COLORS.length]
        return (
          <div key={item.label} className="flex min-w-0 flex-1 flex-col items-center gap-2">
            <span className="text-xs font-medium text-foreground">
              {valueFormatter ? valueFormatter(item.value) : item.value}
            </span>
            <div
              className="w-full rounded-t-md transition-all"
              style={{ height: `${pct}%`, minHeight: item.value > 0 ? 8 : 0, backgroundColor: color }}
              title={`${item.label}: ${item.value}`}
            />
            <span className="max-w-full truncate text-center text-[10px] text-muted-foreground">
              {item.label}
            </span>
          </div>
        )
      })}
    </div>
  )
}

interface DonutChartProps {
  data: ChartDatum[]
  size?: number
  valueFormatter?: (value: number) => string
}

export function DonutChart({ data, size = 180, valueFormatter }: DonutChartProps) {
  const total = data.reduce((sum, item) => sum + item.value, 0)
  if (!total) {
    return (
      <div
        className="flex items-center justify-center rounded-full border text-sm text-muted-foreground"
        style={{ width: size, height: size }}
      >
        Sem dados
      </div>
    )
  }

  let offset = 0
  const radius = 40
  const circumference = 2 * Math.PI * radius
  const segments = data.map((item, index) => {
    const fraction = item.value / total
    const dash = fraction * circumference
    const segment = {
      ...item,
      dash,
      offset,
      color: item.color ?? DEFAULT_COLORS[index % DEFAULT_COLORS.length],
    }
    offset += dash
    return segment
  })

  return (
    <div className="flex items-center gap-6">
      <svg width={size} height={size} viewBox="0 0 100 100" className="shrink-0 -rotate-90">
        <circle cx="50" cy="50" r={radius} fill="none" stroke="hsl(var(--muted))" strokeWidth="12" />
        {segments.map((segment) => (
          <circle
            key={segment.label}
            cx="50"
            cy="50"
            r={radius}
            fill="none"
            stroke={segment.color}
            strokeWidth="12"
            strokeDasharray={`${segment.dash} ${circumference - segment.dash}`}
            strokeDashoffset={-segment.offset}
          />
        ))}
      </svg>
      <ul className="space-y-2 text-sm">
        {segments.map((segment) => (
          <li key={segment.label} className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: segment.color }} />
            <span className="text-muted-foreground">{segment.label}</span>
            <span className="font-medium">
              {valueFormatter ? valueFormatter(segment.value) : segment.value}
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}
