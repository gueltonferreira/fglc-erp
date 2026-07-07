import { Badge } from '@/components/ui/badge'
import { CONTRACT_STATUS_LABELS, type ContractStatus } from '@/types/contract'

const VARIANTS: Record<
  ContractStatus,
  'default' | 'secondary' | 'destructive' | 'outline'
> = {
  draft: 'outline',
  signed: 'secondary',
  active: 'default',
  paid_off: 'default',
  cancelled: 'destructive',
}

interface ContractStatusBadgeProps {
  status: string
}

export function ContractStatusBadge({ status }: ContractStatusBadgeProps) {
  const key = status as ContractStatus
  const label = CONTRACT_STATUS_LABELS[key] ?? status
  const variant = VARIANTS[key] ?? 'outline'
  return <Badge variant={variant}>{label}</Badge>
}
