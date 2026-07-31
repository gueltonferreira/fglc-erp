import { Link } from 'react-router-dom'
import { AlertTriangle } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { formatMoney } from '@/lib/sale-utils'
import type { Settlement } from '@/services/settlements'

interface SettlementWorkflowPanelProps {
  settlement: Settlement
}

const STATUS_VARIANT: Record<string, 'default' | 'secondary' | 'destructive' | 'outline'> = {
  paid: 'default',
  partial: 'secondary',
  pending: 'outline',
  overdue: 'destructive',
  waived: 'secondary',
}

export function SettlementWorkflowPanel({ settlement }: SettlementWorkflowPanelProps) {
  const awaitingSettlement =
    Number(settlement.remaining_balance) > 0 && settlement.status !== 'waived'

  return (
    <Card className={awaitingSettlement ? 'border-amber-500/60' : undefined}>
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between gap-2">
          <CardTitle className="text-base">Liquidação ao Empreendimento</CardTitle>
          <Badge variant={STATUS_VARIANT[settlement.status] ?? 'secondary'}>
            {settlement.status_label}
          </Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        {awaitingSettlement && (
          <div className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-amber-900 dark:text-amber-100">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <div>
              <p className="font-medium">Aguardando liquidação ao empreendimento</p>
              <p className="text-xs text-muted-foreground">
                O encerramento administrativo do negócio permanece bloqueado até regularizar o
                saldo em dívida ({formatMoney(settlement.remaining_balance)}).
              </p>
            </div>
          </div>
        )}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Stat label="Lote" value={settlement.lot_code} />
          <Stat label="Valor da venda" value={formatMoney(settlement.sale_value)} />
          <Stat label="Devido" value={formatMoney(settlement.amount_due)} />
          <Stat label="Pago" value={formatMoney(settlement.amount_paid)} />
        </div>
        <div className="flex items-center justify-between rounded-lg border p-3">
          <div>
            <p className="text-xs text-muted-foreground">Saldo em dívida</p>
            <p className="text-lg font-semibold">{formatMoney(settlement.remaining_balance)}</p>
          </div>
          {settlement.is_overdue && (
            <div className="flex items-center gap-1 text-destructive">
              <AlertTriangle className="h-4 w-4" />
              <span className="text-xs font-medium">Em atraso</span>
            </div>
          )}
        </div>
        <Link
          to="/admin/settlements"
          className="text-sm font-medium text-primary underline-offset-4 hover:underline"
        >
          Gerir liquidações →
        </Link>
      </CardContent>
    </Card>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="font-medium">{value}</p>
    </div>
  )
}
