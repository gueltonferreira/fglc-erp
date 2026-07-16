import type { ReactNode } from 'react'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { buildLotInfoLines, formatLotReference, type LotInfoCardData } from '@/lib/lot-utils'
import { LOT_STATUS_LABELS } from '@/types/lot'
import { cn } from '@/lib/utils'

interface LotInfoCardProps {
  lot: LotInfoCardData
  title?: string
  className?: string
  footer?: ReactNode
  compact?: boolean
}

export function LotInfoCard({ lot, title, className, footer, compact = false }: LotInfoCardProps) {
  const lines = buildLotInfoLines(lot)
  const reference = formatLotReference(lot)

  return (
    <Card className={cn('border-border/80', className)}>
      <CardHeader className={cn('pb-2', compact && 'p-4 pb-2')}>
        <div className="flex items-start justify-between gap-3">
          <div>
            <CardTitle className={cn('text-sm', compact && 'text-base')}>
              {title ?? reference}
            </CardTitle>
            {title && (
              <p className="text-xs text-muted-foreground">{reference}</p>
            )}
          </div>
          <Badge variant="secondary">{LOT_STATUS_LABELS[lot.status] ?? lot.status}</Badge>
        </div>
      </CardHeader>
      <CardContent className={cn('space-y-2 text-sm', compact && 'p-4 pt-0')}>
        <dl className="grid gap-2">
          {lines
            .filter((line) => line.label !== 'Estado')
            .map((line) => (
              <div key={line.label} className="flex justify-between gap-4">
                <dt className="text-muted-foreground">{line.label}</dt>
                <dd className="text-right font-medium">{line.value}</dd>
              </div>
            ))}
        </dl>
        {footer}
      </CardContent>
    </Card>
  )
}
