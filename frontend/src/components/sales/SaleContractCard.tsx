import type { Contract } from '@/types/sales'
import { formatMoney } from '@/lib/sale-utils'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

interface SaleContractCardProps {
  contract: Contract
}

const STATUS_LABELS: Record<string, string> = {
  draft: 'Rascunho',
  signed: 'Assinado',
  active: 'Activo',
  paid_off: 'Quitado',
  cancelled: 'Cancelado',
}

export function SaleContractCard({ contract }: SaleContractCardProps) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between pb-2">
        <CardTitle className="text-base">{contract.contract_number}</CardTitle>
        <Badge variant="outline">{STATUS_LABELS[contract.status] ?? contract.status}</Badge>
      </CardHeader>
      <CardContent className="grid gap-2 text-sm sm:grid-cols-2">
        <div>
          <span className="text-muted-foreground">Modalidade: </span>
          {contract.sale_modality === 'cash' ? 'À vista' : 'Parcelado'}
        </div>
        <div>
          <span className="text-muted-foreground">Valor: </span>
          {formatMoney(contract.total_amount)}
        </div>
        <div>
          <span className="text-muted-foreground">Entrada: </span>
          {formatMoney(contract.down_payment)}
        </div>
        <div>
          <span className="text-muted-foreground">Prestações: </span>
          {contract.installment_count}
        </div>
      </CardContent>
    </Card>
  )
}
