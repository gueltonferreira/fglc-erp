import { Link } from 'react-router-dom'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { GIS_STATUS_LABELS } from '@/modules/gis/theme/status-theme'
import type { GisLotObject } from '@/modules/gis/types/gis'
import { formatMoney } from '@/lib/sale-utils'
import { formatNumber } from '@/lib/utils'

interface MapDevelopmentStatsProps {
  developmentId: string
  developmentName: string
  lots: GisLotObject[]
  lotsWithGeometry: number
  lotsTotal: number
}

export function MapDevelopmentStats({
  developmentId,
  developmentName,
  lots,
  lotsWithGeometry,
  lotsTotal,
}: MapDevelopmentStatsProps) {
  const byStatus: Record<string, number> = {}
  const byBlock: Record<string, { total: number; sold: number }> = {}
  let revenue = 0

  for (const lot of lots) {
    byStatus[lot.status] = (byStatus[lot.status] ?? 0) + 1
    const block = lot.block ?? '—'
    if (!byBlock[block]) byBlock[block] = { total: 0, sold: 0 }
    byBlock[block].total += 1
    if (lot.status === 'sold' || lot.status === 'in_payment') {
      byBlock[block].sold += 1
      if (lot.price) revenue += Number(lot.price)
    }
  }

  const topBlocks = Object.entries(byBlock)
    .sort((a, b) => b[1].total - a[1].total)
    .slice(0, 6)

  const coverage = lotsTotal ? Math.round((lotsWithGeometry / lotsTotal) * 100) : 0

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-base">
          {developmentName} — estatísticas operacionais
        </CardTitle>
      </CardHeader>
      <CardContent className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <Stat label="Disponíveis" value={byStatus.available ?? 0} />
        <Stat label="Reservados" value={byStatus.reserved ?? 0} />
        <Stat label="Em pagamento" value={byStatus.in_payment ?? 0} />
        <Stat label="Quitados" value={byStatus.sold ?? 0} />
        <Stat label="Cobertura GIS" value={`${coverage}%`} hint={`${lotsWithGeometry}/${lotsTotal} polígonos`} />
        <Stat label="Faturação (vendidos)" value={formatMoney(revenue)} />
        <div className="md:col-span-2 xl:col-span-2">
          <p className="mb-2 text-xs font-semibold uppercase text-muted-foreground">Ocupação por quadra</p>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
            {topBlocks.map(([block, stats]) => (
              <div key={block} className="rounded border px-2 py-1 text-sm">
                <span className="font-medium">{block}</span>
                <span className="text-muted-foreground">
                  {' '}
                  — {stats.sold}/{stats.total}
                </span>
              </div>
            ))}
          </div>
        </div>
        <div className="text-xs text-muted-foreground md:col-span-2 xl:col-span-4">
          Estados:{' '}
          {Object.entries(byStatus)
            .map(([s, n]) => `${GIS_STATUS_LABELS[s] ?? s}: ${n}`)
            .join(' · ')}
          {' · '}
          <Link className="text-primary underline" to={`/map?development=${developmentId}`}>
            Abrir mapa operacional
          </Link>
        </div>
      </CardContent>
    </Card>
  )
}

function Stat({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <div>
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="text-2xl font-bold">{typeof value === 'number' ? formatNumber(value) : value}</p>
      {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
    </div>
  )
}
