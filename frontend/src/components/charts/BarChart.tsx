export interface BarChartPoint {
  label: string
  value: number
}

interface BarChartProps {
  data: BarChartPoint[]
  height?: number
}

const WIDTH = 640
const PADDING = { top: 20, right: 16, bottom: 28, left: 16 }

export function BarChart({ data, height = 240 }: BarChartProps) {
  if (data.length === 0) {
    return null
  }

  const innerWidth = WIDTH - PADDING.left - PADDING.right
  const innerHeight = height - PADDING.top - PADDING.bottom

  const max = Math.max(...data.map((d) => d.value)) || 1
  const slot = innerWidth / data.length
  const barWidth = Math.min(slot * 0.55, 48)
  const gridLines = 4

  return (
    <svg viewBox={`0 0 ${WIDTH} ${height}`} className="w-full" role="img" preserveAspectRatio="none">
      {Array.from({ length: gridLines + 1 }).map((_, i) => {
        const y = PADDING.top + (innerHeight / gridLines) * i
        return (
          <line
            key={i}
            x1={PADDING.left}
            y1={y}
            x2={WIDTH - PADDING.right}
            y2={y}
            className="stroke-slate-100 dark:stroke-slate-800"
            strokeWidth={1}
          />
        )
      })}

      {data.map((d, i) => {
        const barHeight = (d.value / max) * innerHeight
        const x = PADDING.left + i * slot + (slot - barWidth) / 2
        const y = PADDING.top + innerHeight - barHeight
        return (
          <g key={d.label}>
            <rect
              x={x}
              y={y}
              width={barWidth}
              height={barHeight}
              rx={6}
              className="fill-brand-500 transition-all hover:fill-brand-600 dark:fill-brand-600 dark:hover:fill-brand-500"
            >
              <title>{`${d.label}: ${d.value}`}</title>
            </rect>
            <text
              x={x + barWidth / 2}
              y={height - 8}
              textAnchor="middle"
              className="fill-slate-400 text-[11px] dark:fill-slate-500"
            >
              {d.label}
            </text>
          </g>
        )
      })}
    </svg>
  )
}
