import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { DataTable, type DataTableColumn } from '@/components/common/DataTable'
import { PageHeader } from '@/components/common/PageHeader'
import { SearchInput } from '@/components/crud/SearchInput'
import { Badge } from '@/components/ui/badge'
import { formatMoney } from '@/lib/sale-utils'
import { receiptService } from '@/services/receipts'
import type { Receipt } from '@/types/receipt'

export function ReceiptsPage() {
  const [search, setSearch] = useState('')

  const { data, isLoading } = useQuery({
    queryKey: ['receipts', search],
    queryFn: () => receiptService.list({ search: search || undefined, limit: 100 }),
  })

  const columns = useMemo<DataTableColumn<Receipt>[]>(
    () => [
      {
        key: 'number',
        header: 'Recibo',
        cell: (row) => (
          <div>
            <p className="font-medium">{row.receipt_number}</p>
            <p className="text-xs text-muted-foreground">{row.contract_number ?? '—'}</p>
          </div>
        ),
      },
      {
        key: 'client',
        header: 'Cliente',
        cell: (row) => row.client_name ?? '—',
      },
      {
        key: 'installment',
        header: 'Prestação',
        cell: (row) =>
          row.installment_number === 0
            ? 'Entrada'
            : row.installment_number != null
              ? `#${row.installment_number}`
              : '—',
      },
      {
        key: 'amount',
        header: 'Valor',
        cell: (row) => formatMoney(row.amount),
      },
      {
        key: 'status',
        header: 'Estado',
        cell: (row) => <Badge variant="secondary">{row.status}</Badge>,
      },
      {
        key: 'issued',
        header: 'Emitido',
        cell: (row) => new Date(row.issued_at).toLocaleDateString('pt-PT'),
      },
    ],
    []
  )

  return (
    <div className="space-y-6">
      <PageHeader
        title="Recibos"
        description="Recibos emitidos automaticamente no registo de pagamentos."
      />

      <SearchInput
        value={search}
        onChange={setSearch}
        placeholder="Pesquisar por número, contrato ou cliente…"
      />

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        loading={isLoading}
        getRowId={(row) => row.id}
        emptyTitle="Nenhum recibo encontrado."
      />
    </div>
  )
}
