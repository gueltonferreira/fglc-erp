import { ArrowRight, GitBranch } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { SALE_WORKFLOW_STATE_LABELS, type WorkflowTransition } from '@/types/workflow'
import { formatDateTime } from '@/lib/locale'
import { cn } from '@/lib/utils'

export interface WorkflowTimelineProps {
  /** Histórico de transições do negócio (campo `transitions` de WorkflowInstance). */
  transitions: WorkflowTransition[]
  className?: string
}

export function WorkflowTimeline({ transitions, className }: WorkflowTimelineProps) {
  const history = transitions.filter((t) => t.from_state !== t.to_state)

  if (history.length === 0) {
    return (
      <p className={cn('text-sm text-muted-foreground', className)}>
        Sem transições registadas.
      </p>
    )
  }

  return (
    <ol className={cn('space-y-3', className)}>
      {history.map((t) => (
        <li key={t.id} className="relative border-l-2 border-muted pl-4 pb-1">
          <div className="absolute -left-[5px] top-1 h-2 w-2 rounded-full bg-primary" />
          <div className="flex flex-wrap items-center gap-1.5 text-sm">
            <Badge variant="outline" className="text-xs">
              {SALE_WORKFLOW_STATE_LABELS[t.from_state as keyof typeof SALE_WORKFLOW_STATE_LABELS] ?? t.from_state}
            </Badge>
            <ArrowRight className="h-3 w-3 text-muted-foreground" />
            <Badge variant="secondary" className="text-xs">
              {SALE_WORKFLOW_STATE_LABELS[t.to_state as keyof typeof SALE_WORKFLOW_STATE_LABELS] ?? t.to_state}
            </Badge>
          </div>
          <p className="mt-1 text-xs text-muted-foreground">
            {formatDateTime(t.transitioned_at)}
            {t.user_name ? ` · ${t.user_name}` : ''}
          </p>
          {t.observations && <p className="mt-0.5 text-xs text-muted-foreground">{t.observations}</p>}
        </li>
      ))}
    </ol>
  )
}

interface WorkflowStateBadgeProps {
  state: string
  label?: string
  className?: string
}

export function WorkflowStateBadge({ state, label, className }: WorkflowStateBadgeProps) {
  const variant =
    state === 'cancelled'
      ? 'destructive'
      : state === 'completed' || state === 'documentation'
        ? 'success'
        : 'secondary'

  return (
    <Badge variant={variant} className={cn('gap-1', className)}>
      <GitBranch className="h-3 w-3" />
      {label ?? SALE_WORKFLOW_STATE_LABELS[state as keyof typeof SALE_WORKFLOW_STATE_LABELS] ?? state}
    </Badge>
  )
}
