import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Search } from 'lucide-react'
import { PageHeader } from '@/components/common/PageHeader'
import { PageState } from '@/components/common/PageState'
import { DataTable, type DataTableColumn } from '@/components/common/DataTable'
import { SalePaymentDialog } from '@/components/sales/SalePaymentDialog'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { formatDateTime } from '@/lib/locale'
import { formatMoney } from '@/lib/sale-utils'
import { notifyAxiosError } from '@/lib/api-error'
import { notify } from '@/lib/notify'
import { financeTasksService, type FinanceTask } from '@/services/finance-tasks'
import { salesService } from '@/services/sales'
import { findPendingDownPayment, findPendingPayment } from '@/lib/workflow-guards'
import { isFullCashPath, resolvePaymentPath } from '@/lib/workflow-path'
import type { Payment } from '@/types/sales'

const FINANCE_TASK_STATUS_LABELS: Record<string, string> = {
  pending: 'Pendente',
  completed: 'Concluída',
  cancelled: 'Cancelada',
}

export function FinanceTasksQueuePage() {
  const navigate = useNavigate()
  const [q, setQ] = useState('')
  const [search, setSearch] = useState('')

  const { data, isLoading, isError } = useQuery({
    queryKey: ['finance-tasks', 'pending', search],
    queryFn: () =>
      financeTasksService.list({
        status: 'pending',
        limit: 100,
        q: search || undefined,
      }),
  })

  const columns: DataTableColumn<FinanceTask>[] = [
    {
      key: 'code',
      header: 'Código',
      cell: (row) => <span className="font-mono font-medium">{row.task_code}</span>,
    },
    {
      key: 'client',
      header: 'Cliente',
      cell: (row) => row.client_name ?? '—',
    },
    {
      key: 'lot',
      header: 'Lote',
      cell: (row) => row.lot_number ?? '—',
    },
    {
      key: 'amount',
      header: 'Valor',
      cell: (row) => formatMoney(Number(row.expected_amount)),
    },
    {
      key: 'seller',
      header: 'Comercial',
      cell: (row) => row.salesperson_name ?? '—',
    },
    {
      key: 'created',
      header: 'Criado',
      cell: (row) => formatDateTime(row.created_at),
    },
    {
      key: 'actions',
      header: '',
      cell: (row) => (
        <Button size="sm" onClick={() => navigate(`/finance/tasks/${row.id}`)}>
          Abrir
        </Button>
      ),
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title="Tarefas financeiras pendentes"
        description="Fila do Caixa — confirme entradas geradas pelo Comercial"
      />
      <div className="flex gap-2">
        <Input
          placeholder="Pesquisar por código ENT-…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') setSearch(q.trim())
          }}
        />
        <Button variant="outline" onClick={() => setSearch(q.trim())}>
          <Search className="mr-1 h-4 w-4" />
          Pesquisar
        </Button>
      </div>
      {isLoading ? (
        <PageState loading skeleton="detail" />
      ) : isError ? (
        <PageState error errorTitle="Não foi possível carregar a fila" />
      ) : (
        <DataTable columns={columns} data={data?.items ?? []} emptyTitle="Sem tarefas pendentes" />
      )}
    </div>
  )
}

export function FinanceTaskDetailPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [paymentTarget, setPaymentTarget] = useState<Payment | null>(null)

  const { data: task, isLoading, isError } = useQuery({
    queryKey: ['finance-tasks', id],
    queryFn: () => financeTasksService.get(id!),
    enabled: !!id,
  })

  const { data: sale } = useQuery({
    queryKey: ['sales', task?.workflow_instance_id],
    queryFn: () => salesService.get(task!.workflow_instance_id),
    enabled: !!task?.workflow_instance_id,
  })

  const pendingPayment = useMemo(() => {
    if (!sale?.contract) return null
    const path = resolvePaymentPath(sale.workflow, sale.contract)
    return isFullCashPath(path)
      ? findPendingPayment(sale.contract) ?? null
      : findPendingDownPayment(sale.contract) ?? null
  }, [sale])

  const confirmMutation = useMutation({
    mutationFn: (values: {
      amount_paid: number
      payment_method?: string
      bank_reference?: string
    }) =>
      financeTasksService.confirm(id!, {
        payment: values,
        notes: 'Confirmação Caixa',
      }),
    onSuccess: async (result) => {
      notify.success(`Tarefa ${result.task.task_code} confirmada`)
      await queryClient.invalidateQueries({ queryKey: ['finance-tasks'] })
      await queryClient.invalidateQueries({ queryKey: ['sales'] })
      await queryClient.invalidateQueries({ queryKey: ['notifications'] })
      setPaymentTarget(null)
      navigate(`/sales/${result.task.workflow_instance_id}`)
    },
    onError: (err) => notifyAxiosError(notify, err, 'Não foi possível confirmar o pagamento'),
  })

  if (isLoading) return <PageState loading skeleton="detail" />
  if (isError || !task) {
    return <PageState error errorTitle="Tarefa não encontrada" />
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={task.task_code}
        description="Confirmação de entrada — Caixa"
        actions={
          <Button variant="outline" asChild>
            <Link to="/finance/tasks">Voltar à fila</Link>
          </Button>
        }
      />
      <div className="grid gap-4 rounded-lg border p-4 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <p className="text-xs text-muted-foreground">Cliente</p>
          <p className="font-medium">{task.client_name}</p>
        </div>
        <div>
          <p className="text-xs text-muted-foreground">Lote</p>
          <p className="font-medium">{task.lot_number}</p>
        </div>
        <div>
          <p className="text-xs text-muted-foreground">Valor esperado</p>
          <p className="font-medium">{formatMoney(Number(task.expected_amount))}</p>
        </div>
        <div>
          <p className="text-xs text-muted-foreground">Estado</p>
          <Badge variant={task.status === 'pending' ? 'warning' : 'success'}>
            {FINANCE_TASK_STATUS_LABELS[task.status] ?? task.status}
          </Badge>
        </div>
        <div>
          <p className="text-xs text-muted-foreground">Negócio</p>
          <Link className="font-medium text-primary underline" to={`/sales/${task.workflow_instance_id}`}>
            {task.workflow_reference ?? task.workflow_instance_id}
          </Link>
        </div>
        <div>
          <p className="text-xs text-muted-foreground">Comercial</p>
          <p className="font-medium">{task.salesperson_name}</p>
        </div>
        <div>
          <p className="text-xs text-muted-foreground">Modalidade</p>
          <p className="font-medium">{task.payment_modality}</p>
        </div>
      </div>

      {task.status === 'pending' ? (
        <div className="flex gap-2">
          <Button
            disabled={!pendingPayment}
            onClick={() => setPaymentTarget(pendingPayment)}
          >
            Registar pagamento e confirmar
          </Button>
          {!pendingPayment && sale ? (
            <p className="self-center text-sm text-muted-foreground">
              A carregar pagamento pendente do contrato…
            </p>
          ) : null}
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">Tarefa já concluída.</p>
      )}

      {paymentTarget ? (
        <SalePaymentDialog
          payment={paymentTarget}
          open={!!paymentTarget}
          onOpenChange={(open) => {
            if (!open) setPaymentTarget(null)
          }}
          loading={confirmMutation.isPending}
          onSubmit={(values) => confirmMutation.mutate(values)}
        />
      ) : null}
    </div>
  )
}
