import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { DataTable, type DataTableColumn } from '@/components/common/DataTable'
import { PageHeader } from '@/components/common/PageHeader'
import { SearchInput } from '@/components/crud/SearchInput'
import { WorkflowStateBadge } from '@/components/workflow/WorkflowTimeline'
import { Badge } from '@/components/ui/badge'
import { formatMoney } from '@/lib/sale-utils'
import { salesService } from '@/services/sales'
import type { SaleListItem } from '@/types/sales'

export function SalesPage() {
  const navigate = useNavigate()
  const [search, setSearch] = useState('')

  const { data, isLoading } = useQuery({
    queryKey: ['sales', search],
    queryFn: () => salesService.list({ search: search || undefined, limit: 100 }),
  })

  const columns = useMemo<DataTableColumn<SaleListItem>[]>(
    () => [
      {
        key: 'reference',
        header: 'Referência',
        cell: (row) => (
          <div>
            <p className="font-medium">{row.reference_number}</p>
            <p className="text-xs text-muted-foreground">{row.development_name ?? '—'}</p>
          </div>
        ),
      },
      {
        key: 'client',
        header: 'Cliente / Lote',
        cell: (row) => (
          <div>
            <p>{row.client_name ?? '—'}</p>
            <p className="text-xs text-muted-foreground">
              {row.lot_number ? `Lote ${row.lot_number}` : 'Sem lote'}
            </p>
          </div>
        ),
      },
      {
        key: 'state',
        header: 'Estado',
        cell: (row) => (
          <WorkflowStateBadge state={row.current_state} label={row.current_state_label} />
        ),
      },
      {
        key: 'contract',
        header: 'Contrato',
        cell: (row) =>
          row.contract_number ? (
            <Badge variant="outline">{row.contract_number}</Badge>
          ) : (
            <span className="text-muted-foreground">—</span>
          ),
      },
      {
        key: 'finance',
        header: 'Financeiro',
        cell: (row) =>
          row.total_amount ? (
            <span className="text-sm">
              {formatMoney(row.total_paid)} / {formatMoney(row.total_amount)}
            </span>
          ) : (
            '—'
          ),
      },
    ],
    [],
  )

  return (
    <div className="space-y-6">
      <PageHeader
        title="Negócios"
        description="Acompanhe o ciclo completo de venda — workflow, contrato e pagamentos."
      />

      <SearchInput
        value={search}
        onChange={setSearch}
        placeholder="Pesquisar por referência, cliente ou lote…"
      />

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        loading={isLoading}
        getRowId={(row) => row.id}
        emptyTitle="Nenhuma venda encontrada."
        onRowClick={(row) => navigate(`/sales/${row.id}`)}
      />
    </div>
  )
}
