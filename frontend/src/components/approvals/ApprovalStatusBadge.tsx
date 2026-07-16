import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import {
  APPROVAL_STATUS_LABELS,
  STEP_STATUS_LABELS,
  type ApprovalStatus,
  type StepStatus,
} from '@/types/approvals'

const STATUS_VARIANT: Record<string, string> = {
  pending: 'bg-amber-500/15 text-amber-700 dark:text-amber-400',
  approved: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-400',
  rejected: 'bg-destructive/15 text-destructive',
  executed: 'bg-primary/15 text-primary',
  expired: 'bg-muted text-muted-foreground',
  escalated: 'bg-orange-500/15 text-orange-700 dark:text-orange-400',
  cancelled: 'bg-muted text-muted-foreground',
  waiting: 'bg-muted text-muted-foreground',
  skipped: 'bg-muted text-muted-foreground',
}

interface ApprovalStatusBadgeProps {
  status: string
  kind?: 'request' | 'step'
  className?: string
}

export function ApprovalStatusBadge({ status, kind = 'request', className }: ApprovalStatusBadgeProps) {
  const label =
    kind === 'step'
      ? (STEP_STATUS_LABELS[status as StepStatus] ?? status)
      : (APPROVAL_STATUS_LABELS[status as ApprovalStatus] ?? status)

  return (
    <Badge variant="outline" className={cn('border-transparent font-medium', STATUS_VARIANT[status], className)}>
      {label}
    </Badge>
  )
}
