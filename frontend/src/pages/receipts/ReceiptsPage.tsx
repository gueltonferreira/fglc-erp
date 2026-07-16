import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { InlineLoader } from '@/components/feedback/LoadingScreen'
import { DataTable, type DataTableColumn } from '@/components/common/DataTable'
import { PageHeader } from '@/components/common/PageHeader'
import { SearchInput } from '@/components/crud/SearchInput'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { formatDate } from '@/lib/locale'
import { formatMoney, paymentLabel } from '@/lib/sale-utils'
import { receiptService } from '@/services/receipts'
import type { Receipt } from '@/types/receipt'

export function ReceiptsPage() {
  const [search, setSearch] = useState('')
  const [selectedId, setSelectedId] = useState<string | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['receipts', search],
    queryFn: () => receiptService.list({ search: search || undefined, limit: 100 }),
  })

  const { data: selected, isLoading: detailLoading } = useQuery({
    queryKey: ['receipts', 'detail', selectedId],
    queryFn: () => receiptService.get(selectedId!),
    enabled: !!selectedId,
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
        cell: (row) => paymentLabel(row.installment_number),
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
        cell: (row) => formatDate(row.issued_at),
      },
      {
        key: 'actions',
        header: '',
        cell: (row) => (
          <Button size="sm" variant="ghost" onClick={() => setSelectedId(row.id)}>
            Ver detalhe
          </Button>
        ),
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

      <Dialog open={!!selectedId} onOpenChange={(open) => !open && setSelectedId(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Detalhe do recibo</DialogTitle>
          </DialogHeader>
          {detailLoading || !selected ? (
            <InlineLoader message="A carregar recibo…" className="py-6" />
          ) : (
            <dl className="space-y-3 text-sm">
              <div className="flex justify-between gap-4">
                <dt className="text-muted-foreground">Número</dt>
                <dd className="font-medium">{selected.receipt_number}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-muted-foreground">Contrato</dt>
                <dd>{selected.contract_number ?? '—'}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-muted-foreground">Cliente</dt>
                <dd>{selected.client_name ?? '—'}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-muted-foreground">Prestação</dt>
                <dd>{paymentLabel(selected.installment_number)}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-muted-foreground">Valor</dt>
                <dd>{formatMoney(selected.amount)}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-muted-foreground">Método</dt>
                <dd>{selected.payment_method ?? '—'}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-muted-foreground">Estado</dt>
                <dd>
                  <Badge variant="secondary">{selected.status}</Badge>
                </dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-muted-foreground">Emitido em</dt>
                <dd>{formatDate(selected.issued_at)}</dd>
              </div>
              {selected.issued_by_name && (
                <div className="flex justify-between gap-4">
                  <dt className="text-muted-foreground">Emitido por</dt>
                  <dd>{selected.issued_by_name}</dd>
                </div>
              )}
              {selected.notes && (
                <div>
                  <dt className="text-muted-foreground">Observações</dt>
                  <dd className="mt-1 whitespace-pre-wrap">{selected.notes}</dd>
                </div>
              )}
            </dl>
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}
