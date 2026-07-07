import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { LeadCard } from '@/components/crm/LeadCard'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import { notify } from '@/lib/notify'
import { leadService } from '@/services/crm'
import { LEAD_PIPELINE_ORDER, type Lead, type LeadStatus, type PipelineColumn } from '@/types/crm'

interface PipelineBoardProps {
  columns: PipelineColumn[]
  onLeadClick: (lead: Lead) => void
  canUpdate?: boolean
}

const COLUMN_COLORS: Record<string, string> = {
  new: 'border-t-blue-500',
  contacted: 'border-t-cyan-500',
  visit_scheduled: 'border-t-violet-500',
  negotiation: 'border-t-amber-500',
  reservation: 'border-t-orange-500',
  converted: 'border-t-green-500',
  lost: 'border-t-red-500',
}

export function PipelineBoard({ columns, onLeadClick, canUpdate = true }: PipelineBoardProps) {
  const queryClient = useQueryClient()
  const [draggingId, setDraggingId] = useState<string | null>(null)

  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      leadService.updateStatus(id, status),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['crm', 'pipeline'] })
      queryClient.invalidateQueries({ queryKey: ['crm', 'leads'] })
      notify.success('Estado atualizado')
    },
    onError: () => notify.error('Não foi possível mover o lead'),
  })

  const columnMap = new Map(columns.map((c) => [c.status, c]))

  const handleDrop = (e: React.DragEvent, targetStatus: string) => {
    e.preventDefault()
    const leadId = e.dataTransfer.getData('leadId')
    if (!leadId || !canUpdate) return
    const lead = columns.flatMap((c) => c.leads).find((l) => l.id === leadId)
    if (lead && lead.status !== targetStatus) {
      if (targetStatus === 'converted') {
        notify.info('Use "Converter" no detalhe do lead para criar cliente')
        return
      }
      statusMutation.mutate({ id: leadId, status: targetStatus })
    }
    setDraggingId(null)
  }

  return (
    <div className="flex gap-4 overflow-x-auto pb-4">
      {LEAD_PIPELINE_ORDER.map((status) => {
        const column = columnMap.get(status) ?? { status, label: status, leads: [] }
        return (
          <div
            key={status}
            className={cn(
              'flex w-72 shrink-0 flex-col rounded-xl border border-t-4 bg-muted/30',
              COLUMN_COLORS[status] ?? 'border-t-muted'
            )}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => handleDrop(e, status)}
          >
            <div className="flex items-center justify-between px-3 py-2.5">
              <h3 className="text-sm font-semibold">{column.label}</h3>
              <Badge variant="secondary">{column.leads.length}</Badge>
            </div>
            <div className="flex flex-1 flex-col gap-2 overflow-y-auto px-2 pb-3" style={{ maxHeight: 'calc(100vh - 280px)' }}>
              {column.leads.map((lead) => (
                <LeadCard
                  key={lead.id}
                  lead={lead}
                  draggable={canUpdate && lead.status !== 'converted'}
                  onDragStart={(e) => {
                    e.dataTransfer.setData('leadId', lead.id)
                    setDraggingId(lead.id)
                  }}
                  onClick={() => onLeadClick(lead)}
                />
              ))}
              {column.leads.length === 0 && (
                <p className="py-8 text-center text-xs text-muted-foreground">
                  Arraste leads para aqui
                </p>
              )}
            </div>
          </div>
        )
      })}
    </div>
  )
}
