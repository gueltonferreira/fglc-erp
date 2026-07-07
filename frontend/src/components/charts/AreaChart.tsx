import { useId } from 'react'

export interface AreaChartPoint {
  label: string
  value: number
}

interface AreaChartProps {
  data: AreaChartPoint[]
  height?: number
  valueFormatter?: (value: number) => string
}

const WIDTH = 640
const PADDING = { top: 20, right: 16, bottom: 28, left: 16 }

export function AreaChart({ data, height = 240, valueFormatter }: AreaChartProps) {
  const gradientId = useId()

  if (data.length === 0) {
    return null
  }

  const innerWidth = WIDTH - PADDING.left - PADDING.right
  const innerHeight = height - PADDING.top - PADDING.bottom

  const max = Math.max(...data.map((d) => d.value))
  const min = Math.min(...data.map((d) => d.value), 0)
  const range = max - min || 1

  const stepX = innerWidth / (data.length - 1 || 1)

  const points = data.map((d, i) => {
    const x = PADDING.left + i * stepX
    const y = PADDING.top + innerHeight - ((d.value - min) / range) * innerHeight
    return { x, y, ...d }
  })

  const linePath = points
    .map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x.toFixed(2)} ${p.y.toFixed(2)}`)
    .join(' ')

  const areaPath = `${linePath} L ${points[points.length - 1].x.toFixed(2)} ${
    PADDING.top + innerHeight
  } L ${points[0].x.toFixed(2)} ${PADDING.top + innerHeight} Z`

  const gridLines = 4

  return (
    <svg
      viewBox={`0 0 ${WIDTH} ${height}`}
      className="w-full"
      role="img"
      preserveAspectRatio="none"
    >
      <defs>
        <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#22c55e" stopOpacity="0.35" />
          <stop offset="100%" stopColor="#22c55e" stopOpacity="0" />
        </linearGradient>
      </defs>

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

      <path d={areaPath} fill={`url(#${gradientId})`} />
      <path
        d={linePath}
        fill="none"
        stroke="#16a34a"
        strokeWidth={2.5}
        strokeLinejoin="round"
        strokeLinecap="round"
      />

      {points.map((p, i) => (
        <g key={i}>
          <circle cx={p.x} cy={p.y} r={3.5} fill="#16a34a" className="stroke-white dark:stroke-slate-900" strokeWidth={2} />
          <text
            x={p.x}
            y={height - 8}
            textAnchor="middle"
            className="fill-slate-400 text-[11px] dark:fill-slate-500"
          >
            {p.label}
          </text>
          {valueFormatter && (
            <title>{`${p.label}: ${valueFormatter(p.value)}`}</title>
          )}
        </g>
      ))}
    </svg>
  )
}
