import type { Payment } from '@/types/sales'
import { formatDate } from '@/lib/locale'
import { formatMoney, paymentLabel, paymentStatusLabel } from '@/lib/sale-utils'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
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

const STATUS_VARIANT: Record<string, 'default' | 'secondary' | 'outline' | 'destructive'> = {
  paid: 'default',
  partial: 'outline',
  pending: 'secondary',
  overdue: 'destructive',
  renegotiated: 'outline',
}

function amountOwed(payment: Payment): number {
  const due = Number(payment.amount_due)
  const paid = Number(payment.amount_paid)
  const penalty = Number(payment.penalty_amount ?? 0)
  const interest = Number(payment.accrued_interest ?? 0)
  const discount = Number(payment.discount_amount ?? 0)
  if (payment.current_balance != null) return Number(payment.current_balance)
  return Math.max(due + penalty + interest - discount - paid, 0)
}

interface SalePaymentListProps {
  payments: Payment[]
  onPay?: (payment: Payment) => void
}

export function SalePaymentList({ payments, onPay }: SalePaymentListProps) {
  if (!payments.length) {
    return <p className="text-sm text-muted-foreground">Sem prestações registadas.</p>
  }

  const sorted = [...payments].sort(
    (a, b) => (a.sort_order ?? 0) - (b.sort_order ?? 0) || (a.installment_number ?? 0) - (b.installment_number ?? 0),
  )

  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Prestação</TableHead>
          <TableHead>Vencimento</TableHead>
          <TableHead>Original</TableHead>
          <TableHead>Pago</TableHead>
          <TableHead>Saldo</TableHead>
          <TableHead>Estado</TableHead>
          <TableHead className="text-right">Acções</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {sorted.map((payment) => {
          const canPay = ['pending', 'partial', 'overdue', 'renegotiated'].includes(payment.status)
          const owed = amountOwed(payment)
          return (
            <TableRow key={payment.id}>
              <TableCell>{paymentLabel(payment.installment_number)}</TableCell>
              <TableCell>{formatDate(payment.due_date)}</TableCell>
              <TableCell>{formatMoney(payment.original_amount ?? payment.amount_due)}</TableCell>
              <TableCell>{formatMoney(payment.amount_paid)}</TableCell>
              <TableCell>{formatMoney(owed)}</TableCell>
              <TableCell>
                <Badge variant={STATUS_VARIANT[payment.status] ?? 'outline'}>
                  {paymentStatusLabel(payment.status)}
                </Badge>
              </TableCell>
              <TableCell className="text-right">
                {canPay && owed > 0 && onPay && (
                  <Can permission={PERMISSIONS.PAYMENTS_CREATE}>
                    <Button size="sm" variant="outline" onClick={() => onPay(payment)}>
                      Registar pagamento
                    </Button>
                  </Can>
                )}
              </TableCell>
            </TableRow>
          )
        })}
      </TableBody>
    </Table>
  )
}
