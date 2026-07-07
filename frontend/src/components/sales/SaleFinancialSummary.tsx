import type { ContractSummary } from '@/types/sales'
import { formatMoney } from '@/lib/sale-utils'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

interface SaleFinancialSummaryProps {
  summary: ContractSummary
}

export function SaleFinancialSummary({ summary }: SaleFinancialSummaryProps) {
  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-base">Resumo financeiro</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <p className="text-xs text-muted-foreground">Valor total</p>
          <p className="font-medium">{formatMoney(summary.total_amount)}</p>
        </div>
        <div>
          <p className="text-xs text-muted-foreground">Pago</p>
          <p className="font-medium text-emerald-600 dark:text-emerald-400">
            {formatMoney(summary.total_paid)}
          </p>
        </div>
        <div>
          <p className="text-xs text-muted-foreground">Saldo</p>
          <p className="font-medium">{formatMoney(summary.balance)}</p>
        </div>
        <div>
          <p className="text-xs text-muted-foreground">Prestações</p>
          <p className="font-medium">
            {summary.paid_count}/{summary.payments_count}
          </p>
        </div>
      </CardContent>
    </Card>
  )
}
