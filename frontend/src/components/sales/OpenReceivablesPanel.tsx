import { useQuery } from '@tanstack/react-query'
import { formatMoney, paymentLabel } from '@/lib/sale-utils'
import { formatDate } from '@/lib/locale'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Can } from '@/components/auth/Can'
import { PERMISSIONS } from '@/types/auth'
import { financeService } from '@/services/finance'
import type { Receivable } from '@/types/sales'

interface OpenReceivablesPanelProps {
  contractId: string
  onPay?: (paymentId: string) => void
  onRenegotiate?: () => void
}

export function OpenReceivablesPanel({
  contractId,
  onPay,
  onRenegotiate,
}: OpenReceivablesPanelProps) {
  const { data: receivables = [], isLoading } = useQuery({
    queryKey: ['finance', 'receivables', contractId],
    queryFn: () => financeService.listReceivables(contractId),
    enabled: !!contractId,
  })

  if (isLoading) {
    return <p className="text-sm text-muted-foreground">A carregar cobranças...</p>
  }

  if (!receivables.length) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Cobranças em Aberto</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">Sem cobranças em aberto neste contrato.</p>
        </CardContent>
      </Card>
    )
  }

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between gap-4">
        <CardTitle className="text-base">Cobranças em Aberto</CardTitle>
        {onRenegotiate && (
          <Can permission={PERMISSIONS.CONTRACTS_UPDATE}>
            <Button size="sm" variant="outline" onClick={onRenegotiate}>
              Renegociar
            </Button>
          </Can>
        )}
      </CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Referência</TableHead>
              <TableHead>Prestação</TableHead>
              <TableHead>Vencimento</TableHead>
              <TableHead>Saldo</TableHead>
              <TableHead>Juros</TableHead>
              <TableHead>Multa</TableHead>
              <TableHead>Atraso</TableHead>
              <TableHead className="text-right">Acções</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {receivables.map((r: Receivable) => (
              <TableRow key={r.id}>
                <TableCell className="font-mono text-xs">{r.reference_number}</TableCell>
                <TableCell>
                  {r.installment_number != null
                    ? paymentLabel(r.installment_number)
                    : 'Entrada'}
                </TableCell>
                <TableCell>{formatDate(r.due_date)}</TableCell>
                <TableCell className="font-medium">{formatMoney(r.total_balance)}</TableCell>
                <TableCell>{formatMoney(r.interest_balance)}</TableCell>
                <TableCell>{formatMoney(r.penalty_balance)}</TableCell>
                <TableCell>
                  {r.days_overdue > 0 ? (
                    <Badge variant="destructive">{r.days_overdue} dias</Badge>
                  ) : (
                    '—'
                  )}
                </TableCell>
                <TableCell className="text-right">
                  {onPay && (
                    <Can permission={PERMISSIONS.PAYMENTS_CREATE}>
                      <Button size="sm" onClick={() => onPay(r.payment_id)}>
                        Receber pagamento
                      </Button>
                    </Can>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  )
}
