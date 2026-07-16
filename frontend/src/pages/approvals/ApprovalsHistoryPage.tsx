import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { Eye, Inbox } from 'lucide-react'
import { ApprovalStatusBadge } from '@/components/approvals/ApprovalStatusBadge'
import { DataTable, type DataTableColumn } from '@/components/common/DataTable'
import { PageHeader } from '@/components/common/PageHeader'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { formatDateTime, formatMetical } from '@/lib/locale'
import { approvalsService, type ApprovalRequest } from '@/services/approvals'
import { APPROVAL_STATUS_LABELS, type ApprovalStatus } from '@/types/approvals'

const STATUS_OPTIONS = Object.entries(APPROVAL_STATUS_LABELS) as [ApprovalStatus, string][]

export function ApprovalsHistoryPage() {
  const navigate = useNavigate()
  const [status, setStatus] = useState<string>('all')
  const [operation, setOperation] = useState('')
  const [search, setSearch] = useState('')

  const { data, isLoading } = useQuery({
    queryKey: ['approvals', 'history', status, operation, search],
    queryFn: () =>
      approvalsService.listRequests({
        limit: 100,
        status: status === 'all' ? undefined : status,
        operation: operation.trim() || undefined,
        search: search.trim() || undefined,
      }),
  })

  const columns: DataTableColumn<ApprovalRequest>[] = [
    {
      key: 'ref',
      header: 'Referência',
      cell: (row) => (
        <div>
          <p className="font-medium">{row.reference_number}</p>
          <p className="text-xs text-muted-foreground">{row.operation_code}</p>
        </div>
      ),
    },
    {
      key: 'subject',
      header: 'Assunto',
      cell: (row) => (
        <div>
          <p className="font-medium">{row.subject_type}</p>
          <p className="text-xs text-muted-foreground">{row.subject_id}</p>
        </div>
      ),
    },
    {
      key: 'requester',
      header: 'Solicitante',
      cell: (row) => row.requested_by_name ?? row.requested_by_id,
    },
    {
      key: 'amount',
      header: 'Valor',
      cell: (row) => formatMetical(row.amount),
    },
    {
      key: 'created',
      header: 'Criado em',
      cell: (row) => formatDateTime(row.created_at),
    },
    {
      key: 'status',
      header: 'Estado',
      cell: (row) => <ApprovalStatusBadge status={row.status} />,
    },
    {
      key: 'actions',
      header: '',
      cell: (row) => (
        <div className="flex justify-end">
          <Button variant="ghost" size="icon" asChild aria-label="Ver detalhe">
            <Link to={`/approvals/${row.id}`}>
              <Eye className="h-4 w-4" />
            </Link>
          </Button>
        </div>
      ),
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title="Histórico de Aprovações"
        description="Consulta de todos os pedidos de aprovação registados."
        actions={
          <Button variant="outline" asChild>
            <Link to="/approvals/inbox">
              <Inbox className="mr-2 h-4 w-4" />
              Caixa de entrada
            </Link>
          </Button>
        }
      />

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="space-y-2">
          <Label htmlFor="history-status">Estado</Label>
          <Select value={status} onValueChange={setStatus}>
            <SelectTrigger id="history-status">
              <SelectValue placeholder="Todos" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">Todos</SelectItem>
              {STATUS_OPTIONS.map(([value, label]) => (
                <SelectItem key={value} value={value}>
                  {label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="space-y-2">
          <Label htmlFor="history-operation">Operação</Label>
          <Input
            id="history-operation"
            value={operation}
            onChange={(e) => setOperation(e.target.value)}
            placeholder="Ex.: contract.cancel"
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="history-search">Pesquisa</Label>
          <Input
            id="history-search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Referência ou assunto"
          />
        </div>
      </div>

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        loading={isLoading}
        getRowId={(row) => row.id}
        emptyTitle="Nenhum pedido encontrado com os filtros seleccionados."
        onRowClick={(row) => navigate(`/approvals/${row.id}`)}
      />
    </div>
  )
}
