import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { Can } from '@/components/auth/Can'
import { WorkflowStateBadge, WorkflowTimeline } from '@/components/workflow/WorkflowTimeline'
import { notify } from '@/lib/notify'
import { lotService } from '@/services/resources'
import { workflowService } from '@/services/workflow'
import { PERMISSIONS } from '@/types/auth'

interface WorkflowPanelProps {
  leadId: string
  developmentId?: string | null
  enabled?: boolean
}

export function WorkflowPanel({ leadId, developmentId, enabled = true }: WorkflowPanelProps) {
  const queryClient = useQueryClient()
  const [selectedTransition, setSelectedTransition] = useState<string>('')
  const [reason, setReason] = useState('')
  const [selectedLotId, setSelectedLotId] = useState<string>('')

  const { data: workflow, isLoading, isError } = useQuery({
    queryKey: ['workflow', 'sales', 'lead', leadId],
    queryFn: () => workflowService.getByLead(leadId),
    enabled: enabled && !!leadId,
    retry: false,
  })

  const { data: allowed } = useQuery({
    queryKey: ['workflow', 'sales', workflow?.id, 'allowed'],
    queryFn: () => workflowService.getAllowedTransitions(workflow!.id),
    enabled: !!workflow?.id,
  })

  const { data: lotsData } = useQuery({
    queryKey: ['lots', { development_id: developmentId }],
    queryFn: () =>
      lotService.list({
        development_id: developmentId!,
        limit: 200,
        status: 'available',
      }),
    enabled: !!developmentId && enabled,
  })

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['workflow'] })
    queryClient.invalidateQueries({ queryKey: ['crm'] })
    queryClient.invalidateQueries({ queryKey: ['lots'] })
  }

  const linkLotMutation = useMutation({
    mutationFn: (lotId: string) => workflowService.link(workflow!.id, { lot_id: lotId }),
    onSuccess: () => {
      invalidate()
      notify.success('Lote associado ao fluxo de venda')
    },
    onError: () => notify.error('Não foi possível associar o lote'),
  })

  const transitionMutation = useMutation({
    mutationFn: () =>
      workflowService.transition(workflow!.id, {
        to_state: selectedTransition,
        observations: reason || undefined,
      }),
    onSuccess: () => {
      invalidate()
      setSelectedTransition('')
      setReason('')
      notify.success('Estado actualizado')
    },
    onError: (err: { response?: { data?: { detail?: string } } }) => {
      notify.error(err.response?.data?.detail ?? 'Transição inválida')
    },
  })

  const startMutation = useMutation({
    mutationFn: () => workflowService.start({ lead_id: leadId }),
    onSuccess: () => {
      invalidate()
      notify.success('Fluxo de venda iniciado')
    },
    onError: () => notify.error('Não foi possível iniciar o fluxo de venda'),
  })

  if (isLoading) {
    return <p className="text-sm text-muted-foreground">A carregar fluxo de venda…</p>
  }

  if (isError || !workflow) {
    return (
      <Can permission={PERMISSIONS.WORKFLOW_SALES_CREATE}>
        <div className="rounded-lg border border-dashed p-4 text-center">
          <p className="mb-2 text-sm text-muted-foreground">
            Este lead ainda não tem fluxo de venda activo.
          </p>
          <Button size="sm" loading={startMutation.isPending} onClick={() => startMutation.mutate()}>
            Iniciar fluxo de venda
          </Button>
        </div>
      </Can>
    )
  }

  const isTerminal = workflow.current_state === 'cancelled' || workflow.current_state === 'completed'
  const needsLot =
    !workflow.lot_id &&
    allowed?.allowed.some((t) => t.state === 'reservation')

  return (
    <div className="space-y-4 rounded-lg border p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-sm font-medium">Fluxo de Venda</p>
          <p className="text-xs text-muted-foreground">{workflow.reference_number}</p>
        </div>
        <WorkflowStateBadge state={workflow.current_state} label={workflow.current_state_label} />
      </div>

      {needsLot && developmentId && (
        <Can permission={PERMISSIONS.WORKFLOW_SALES_TRANSITION}>
          <div className="space-y-2">
            <Label className="text-xs">Associar lote (obrigatório para Reserva)</Label>
            <div className="flex gap-2">
              <Select value={selectedLotId} onValueChange={setSelectedLotId}>
                <SelectTrigger className="flex-1">
                  <SelectValue placeholder="Seleccionar lote" />
                </SelectTrigger>
                <SelectContent>
                  {(lotsData?.items ?? []).map((lot) => (
                    <SelectItem key={lot.id} value={lot.id}>
                      Lote {lot.lot_number}{lot.block ? ` · Bloco ${lot.block}` : ''}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Button
                size="sm"
                variant="outline"
                disabled={!selectedLotId}
                loading={linkLotMutation.isPending}
                onClick={() => linkLotMutation.mutate(selectedLotId)}
              >
                Associar
              </Button>
            </div>
          </div>
        </Can>
      )}

      {!isTerminal && (
        <Can permission={PERMISSIONS.WORKFLOW_SALES_TRANSITION}>
          <div className="space-y-2">
            <Label className="text-xs">Avançar estado</Label>
            <Select value={selectedTransition} onValueChange={setSelectedTransition}>
              <SelectTrigger>
                <SelectValue placeholder="Seleccionar próximo estado" />
              </SelectTrigger>
              <SelectContent>
                {(allowed?.allowed ?? []).map((t) => (
                  <SelectItem key={t.state} value={t.state}>
                    {t.label}
                    {t.requires_financial_permission ? ' (financeiro)' : ''}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {selectedTransition === 'cancelled' && (
              <Textarea
                placeholder="Motivo do cancelamento (obrigatório)"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                rows={2}
              />
            )}
            <Button
              size="sm"
              disabled={
                !selectedTransition ||
                (selectedTransition === 'cancelled' && !reason.trim())
              }
              loading={transitionMutation.isPending}
              onClick={() => transitionMutation.mutate()}
            >
              Confirmar transição
            </Button>
          </div>
        </Can>
      )}

      <div>
        <p className="mb-2 text-xs font-medium text-muted-foreground">Histórico</p>
        <WorkflowTimeline workflow={workflow} />
      </div>
    </div>
  )
}
