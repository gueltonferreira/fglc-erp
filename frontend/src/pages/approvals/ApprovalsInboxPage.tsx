import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { Check, Eye, History, X } from 'lucide-react'
import { ApprovalStatusBadge } from '@/components/approvals/ApprovalStatusBadge'
import { Can } from '@/components/auth/Can'
import { DataTable, type DataTableColumn } from '@/components/common/DataTable'
import { PageHeader } from '@/components/common/PageHeader'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { formatDateTime } from '@/lib/locale'
import { formatMetical } from '@/lib/locale'
import { notify } from '@/lib/notify'
import { ApprovalsKpiSection } from '@/pages/approvals/ApprovalsKpisPage'
import { approvalsService, type ApprovalRequest } from '@/services/approvals'
import { PERMISSIONS } from '@/types/auth'

export function ApprovalsInboxPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [decideTarget, setDecideTarget] = useState<ApprovalRequest | null>(null)
  const [decideAction, setDecideAction] = useState<'approve' | 'reject'>('approve')
  const [comment, setComment] = useState('')

  const { data, isLoading } = useQuery({
    queryKey: ['approvals', 'inbox'],
    queryFn: () => approvalsService.listInbox({ limit: 100 }),
  })

  const decideMutation = useMutation({
    mutationFn: () => {
      if (!decideTarget) throw new Error('missing target')
      return approvalsService.decide(decideTarget.id, {
        action: decideAction,
        comment: comment.trim() || undefined,
      })
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['approvals'] })
      notify.success(decideAction === 'approve' ? 'Pedido aprovado' : 'Pedido rejeitado')
      setDecideTarget(null)
      setComment('')
    },
    onError: (err: { response?: { data?: { detail?: string } } }) => {
      notify.error(err.response?.data?.detail ?? 'Não foi possível registar a decisão')
    },
  })

  const openDecide = (row: ApprovalRequest, action: 'approve' | 'reject') => {
    setDecideTarget(row)
    setDecideAction(action)
    setComment('')
  }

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
      key: 'sla',
      header: 'Prazo SLA',
      cell: (row) => (row.sla_deadline_at ? formatDateTime(row.sla_deadline_at) : '—'),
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
        <div className="flex justify-end gap-1">
          <Button variant="ghost" size="icon" asChild aria-label="Ver detalhe">
            <Link to={`/approvals/${row.id}`}>
              <Eye className="h-4 w-4" />
            </Link>
          </Button>
          <Can permission={PERMISSIONS.APPROVALS_DECIDE}>
            <Button
              variant="ghost"
              size="icon"
              aria-label="Aprovar"
              onClick={() => openDecide(row, 'approve')}
            >
              <Check className="h-4 w-4 text-emerald-600" />
            </Button>
            <Button
              variant="ghost"
              size="icon"
              aria-label="Rejeitar"
              onClick={() => openDecide(row, 'reject')}
            >
              <X className="h-4 w-4 text-destructive" />
            </Button>
          </Can>
        </div>
      ),
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title="Caixa de Entrada"
        description="Pedidos de aprovação que aguardam a sua decisão."
        actions={
          <Button variant="outline" asChild>
            <Link to="/approvals/history">
              <History className="mr-2 h-4 w-4" />
              Histórico
            </Link>
          </Button>
        }
      />

      <ApprovalsKpiSection />

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        loading={isLoading}
        getRowId={(row) => row.id}
        emptyTitle="Nenhum pedido pendente na sua caixa de entrada."
        onRowClick={(row) => navigate(`/approvals/${row.id}`)}
      />

      <Dialog open={!!decideTarget} onOpenChange={(open) => !open && setDecideTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>
              {decideAction === 'approve' ? 'Aprovar pedido' : 'Rejeitar pedido'}
            </DialogTitle>
          </DialogHeader>
          {decideTarget && (
            <div className="space-y-4">
              <p className="text-sm text-muted-foreground">
                {decideTarget.reference_number} — {decideTarget.operation_code}
              </p>
              <div className="space-y-2">
                <Label htmlFor="decide-comment">Comentário</Label>
                <Textarea
                  id="decide-comment"
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  placeholder={
                    decideAction === 'reject'
                      ? 'Indique o motivo da rejeição (opcional)'
                      : 'Comentário opcional'
                  }
                  rows={3}
                />
              </div>
            </div>
          )}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => setDecideTarget(null)}>
              Cancelar
            </Button>
            <Button
              type="button"
              variant={decideAction === 'reject' ? 'destructive' : 'default'}
              disabled={decideMutation.isPending}
              onClick={() => decideMutation.mutate()}
            >
              {decideAction === 'approve' ? 'Aprovar' : 'Rejeitar'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
