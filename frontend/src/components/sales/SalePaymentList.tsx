import type { Payment } from '@/types/sales'
import { formatMoney, paymentLabel } from '@/lib/sale-utils'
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
  pending: 'secondary',
  cancelled: 'destructive',
}

interface SalePaymentListProps {
  payments: Payment[]
  onPay?: (payment: Payment) => void
}

export function SalePaymentList({ payments, onPay }: SalePaymentListProps) {
  if (!payments.length) {
    return <p className="text-sm text-muted-foreground">Sem prestações registadas.</p>
  }

  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Prestação</TableHead>
          <TableHead>Vencimento</TableHead>
          <TableHead>Valor</TableHead>
          <TableHead>Estado</TableHead>
          <TableHead className="text-right">Acções</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {payments.map((payment) => (
          <TableRow key={payment.id}>
            <TableCell>{paymentLabel(payment.installment_number)}</TableCell>
            <TableCell>{new Date(payment.due_date).toLocaleDateString('pt-PT')}</TableCell>
            <TableCell>{formatMoney(payment.amount_due)}</TableCell>
            <TableCell>
              <Badge variant={STATUS_VARIANT[payment.status] ?? 'outline'}>
                {payment.status === 'paid' ? 'Pago' : payment.status === 'pending' ? 'Pendente' : payment.status}
              </Badge>
            </TableCell>
            <TableCell className="text-right">
              {payment.status === 'pending' && onPay && (
                <Can permission={PERMISSIONS.PAYMENTS_CREATE}>
                  <Button size="sm" variant="outline" onClick={() => onPay(payment)}>
                    Registar pagamento
                  </Button>
                </Can>
              )}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
