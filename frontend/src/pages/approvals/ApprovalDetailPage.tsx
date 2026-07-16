import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Check, X } from 'lucide-react'
import { ApprovalStatusBadge } from '@/components/approvals/ApprovalStatusBadge'
import { Can } from '@/components/auth/Can'
import { PageHeader } from '@/components/common/PageHeader'
import { PageState } from '@/components/common/PageState'
import { useConfirm } from '@/components/providers/ConfirmProvider'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { useAuth } from '@/contexts/AuthContext'
import { formatDateTime, formatMetical } from '@/lib/locale'
import { notify } from '@/lib/notify'
import { approvalsService } from '@/services/approvals'
import {
  APPROVAL_MODE_LABELS,
  RESOLVER_TYPE_LABELS,
  type ApprovalMode,
} from '@/types/approvals'
import { PERMISSIONS } from '@/types/auth'

export function ApprovalDetailPage() {
  const { id } = useParams<{ id: string }>()
  const confirm = useConfirm()
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const [decideOpen, setDecideOpen] = useState(false)
  const [decideAction, setDecideAction] = useState<'approve' | 'reject'>('approve')
  const [comment, setComment] = useState('')

  const { data, isLoading, isError } = useQuery({
    queryKey: ['approvals', 'request', id],
    queryFn: () => approvalsService.getRequest(id!),
    enabled: !!id,
  })

  const decideMutation = useMutation({
    mutationFn: () =>
      approvalsService.decide(id!, {
        action: decideAction,
        comment: comment.trim() || undefined,
        expected_version: data?.lock_version,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['approvals'] })
      notify.success(decideAction === 'approve' ? 'Pedido aprovado' : 'Pedido rejeitado')
      setDecideOpen(false)
      setComment('')
    },
    onError: (err: { response?: { data?: { detail?: string } } }) => {
      notify.error(err.response?.data?.detail ?? 'Não foi possível registar a decisão')
    },
  })

  const cancelMutation = useMutation({
    mutationFn: (reason?: string) => approvalsService.cancel(id!, reason),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['approvals'] })
      notify.success('Pedido cancelado')
    },
    onError: (err: { response?: { data?: { detail?: string } } }) => {
      notify.error(err.response?.data?.detail ?? 'Não foi possível cancelar o pedido')
    },
  })

  const openDecide = (action: 'approve' | 'reject') => {
    setDecideAction(action)
    setComment('')
    setDecideOpen(true)
  }

  const handleCancel = async () => {
    const ok = await confirm({
      title: 'Cancelar pedido?',
      description: 'O pedido de aprovação será cancelado e não poderá ser retomado.',
      destructive: true,
      confirmText: 'Cancelar pedido',
    })
    if (ok) cancelMutation.mutate(undefined)
  }

  if (isLoading) {
    return <PageState loading skeleton="detail" loadingMessage="A carregar pedido…" />
  }

  if (isError || !data) {
    return (
      <PageState
        error
        errorTitle="Pedido não encontrado"
        errorDescription="O pedido solicitado não existe ou não tem permissão para o visualizar."
      />
    )
  }

  const canDecide = data.status === 'pending' || data.status === 'escalated'
  const canCancel =
    data.status === 'pending' &&
    (data.requested_by_id === user?.id || user?.is_superuser)

  return (
    <div className="space-y-6">
      <PageHeader
        title={data.reference_number}
        description={`${data.entity}.${data.action} — ${data.subject_type}`}
        actions={
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" asChild>
              <Link to="/approvals/inbox">
                <ArrowLeft className="mr-2 h-4 w-4" />
                Voltar
              </Link>
            </Button>
            {canDecide && (
              <Can permission={PERMISSIONS.APPROVALS_DECIDE}>
                <Button variant="default" onClick={() => openDecide('approve')}>
                  <Check className="mr-2 h-4 w-4" />
                  Aprovar
                </Button>
                <Button variant="destructive" onClick={() => openDecide('reject')}>
                  <X className="mr-2 h-4 w-4" />
                  Rejeitar
                </Button>
              </Can>
            )}
            {canCancel && (
              <Can permission={PERMISSIONS.APPROVALS_REQUEST}>
                <Button variant="outline" onClick={handleCancel} disabled={cancelMutation.isPending}>
                  Cancelar pedido
                </Button>
              </Can>
            )}
          </div>
        }
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Resumo</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2">
            <div>
              <p className="text-sm text-muted-foreground">Entidade / Acção</p>
              <p className="mt-1 font-medium">
                {data.entity}.{data.action}
              </p>
              <p className="text-xs text-muted-foreground">{data.operation_code}</p>
            </div>
            <div>
              <p className="text-sm text-muted-foreground">Versão (lock)</p>
              <p className="mt-1 font-medium">{data.lock_version}</p>
            </div>
            <div>
              <p className="text-sm text-muted-foreground">Estado</p>
              <div className="mt-1">
                <ApprovalStatusBadge status={data.status} />
              </div>
            </div>
            <div>
              <p className="text-sm text-muted-foreground">Modo</p>
              <p className="mt-1 font-medium">
                {APPROVAL_MODE_LABELS[data.mode as ApprovalMode] ?? data.mode}
              </p>
            </div>
            <div>
              <p className="text-sm text-muted-foreground">Solicitante</p>
              <p className="mt-1 font-medium">{data.requested_by_name ?? data.requested_by_id}</p>
            </div>
            <div>
              <p className="text-sm text-muted-foreground">Valor</p>
              <p className="mt-1 font-medium">{formatMetical(data.amount)}</p>
            </div>
            <div>
              <p className="text-sm text-muted-foreground">Assunto</p>
              <p className="mt-1 font-medium">{data.subject_type}</p>
              <p className="text-xs text-muted-foreground">{data.subject_id}</p>
            </div>
            <div>
              <p className="text-sm text-muted-foreground">Prazo SLA</p>
              <p className="mt-1 font-medium">
                {data.sla_deadline_at ? formatDateTime(data.sla_deadline_at) : '—'}
              </p>
            </div>
            <div>
              <p className="text-sm text-muted-foreground">Criado em</p>
              <p className="mt-1 font-medium">{formatDateTime(data.created_at)}</p>
            </div>
            <div>
              <p className="text-sm text-muted-foreground">Escalada</p>
              <p className="mt-1 font-medium">Nível {data.escalation_level}</p>
            </div>
            {data.request_metadata && Object.keys(data.request_metadata).length > 0 && (
              <div className="sm:col-span-2">
                <p className="text-sm text-muted-foreground">Metadata</p>
                <pre className="mt-1 overflow-auto rounded-md bg-muted p-2 text-xs">
                  {JSON.stringify(data.request_metadata, null, 2)}
                </pre>
              </div>
            )}
            {data.rejection_reason && (
              <div className="sm:col-span-2">
                <p className="text-sm text-muted-foreground">Motivo da rejeição</p>
                <p className="mt-1">{data.rejection_reason}</p>
              </div>
            )}
            {data.notes && (
              <div className="sm:col-span-2">
                <p className="text-sm text-muted-foreground">Notas</p>
                <p className="mt-1">{data.notes}</p>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Execução</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {data.execution ? (
              <>
                <div>
                  <p className="text-sm text-muted-foreground">Estado</p>
                  <Badge variant="outline" className="mt-1">
                    {data.execution.status}
                  </Badge>
                </div>
                {data.executed_at && (
                  <div>
                    <p className="text-sm text-muted-foreground">Executado em</p>
                    <p className="mt-1 font-medium">{formatDateTime(data.executed_at)}</p>
                  </div>
                )}
                {data.execution.error_message && (
                  <div>
                    <p className="text-sm text-muted-foreground">Erro</p>
                    <p className="mt-1 text-sm text-destructive">{data.execution.error_message}</p>
                  </div>
                )}
              </>
            ) : (
              <p className="text-sm text-muted-foreground">Ainda não executado.</p>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Etapas</CardTitle>
        </CardHeader>
        <CardContent>
          {data.steps.length === 0 ? (
            <p className="text-sm text-muted-foreground">Sem etapas definidas.</p>
          ) : (
            <div className="space-y-3">
              {data.steps.map((step) => (
                <div
                  key={step.id}
                  className="flex flex-col gap-2 rounded-lg border p-4 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div>
                    <p className="font-medium">
                      {step.step_order}. {step.name}
                    </p>
                    <p className="text-sm text-muted-foreground">
                      {RESOLVER_TYPE_LABELS[step.resolver_type] ?? step.resolver_type}:{' '}
                      {step.resolver_value}
                    </p>
                    {step.assignee_name && (
                      <p className="text-sm text-muted-foreground">
                        Responsável: {step.assignee_name}
                      </p>
                    )}
                    {step.sla_deadline_at && (
                      <p className="text-xs text-muted-foreground">
                        SLA: {formatDateTime(step.sla_deadline_at)}
                      </p>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-muted-foreground">
                      {step.approval_count}/{step.required_approvals}
                    </span>
                    <ApprovalStatusBadge status={step.status} kind="step" />
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Decisões</CardTitle>
        </CardHeader>
        <CardContent>
          {data.decisions.length === 0 ? (
            <p className="text-sm text-muted-foreground">Nenhuma decisão registada.</p>
          ) : (
            <div className="space-y-3">
              {data.decisions.map((decision) => (
                <div key={decision.id} className="rounded-lg border p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-medium">{decision.actor_name ?? decision.actor_id}</p>
                    <Badge variant="outline">{decision.action}</Badge>
                  </div>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {formatDateTime(decision.created_at)}
                  </p>
                  {decision.comment && <p className="mt-2 text-sm">{decision.comment}</p>}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {data.payload && Object.keys(data.payload).length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Dados do pedido</CardTitle>
          </CardHeader>
          <CardContent>
            <pre className="overflow-x-auto rounded-lg bg-muted p-4 text-xs">
              {JSON.stringify(data.payload, null, 2)}
            </pre>
          </CardContent>
        </Card>
      )}

      <Dialog open={decideOpen} onOpenChange={setDecideOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>
              {decideAction === 'approve' ? 'Aprovar pedido' : 'Rejeitar pedido'}
            </DialogTitle>
          </DialogHeader>
          <div className="space-y-2">
            <Label htmlFor="detail-comment">Comentário</Label>
            <Textarea
              id="detail-comment"
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              rows={3}
            />
          </div>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => setDecideOpen(false)}>
              Cancelar
            </Button>
            <Button
              type="button"
              variant={decideAction === 'reject' ? 'destructive' : 'default'}
              disabled={decideMutation.isPending}
              onClick={() => decideMutation.mutate()}
            >
              Confirmar
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
