import { useQuery } from '@tanstack/react-query'
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Inbox,
  Timer,
  XCircle,
} from 'lucide-react'
import { StatCard } from '@/components/dashboard/StatCard'
import { formatNumber } from '@/lib/utils'
import { approvalsService } from '@/services/approvals'

export function ApprovalsKpiSection() {
  const { data, isLoading } = useQuery({
    queryKey: ['approvals', 'kpis'],
    queryFn: () => approvalsService.getKpis(),
  })

  if (isLoading || !data) {
    return (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="h-32 animate-pulse rounded-xl bg-muted" />
        ))}
      </div>
    )
  }

  const avgHours =
    data.avg_decision_hours != null ? `${data.avg_decision_hours.toFixed(1)} h` : '—'

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <StatCard
        index={0}
        title="Caixa de entrada"
        value={formatNumber(data.inbox_count)}
        icon={Inbox}
        subtitle="aguardam a sua acção"
      />
      <StatCard
        index={1}
        title="Pendentes"
        value={formatNumber(data.pending)}
        icon={Clock}
        subtitle="no sistema"
      />
      <StatCard
        index={2}
        title="Atrasados"
        value={formatNumber(data.overdue)}
        icon={AlertTriangle}
        subtitle="fora do SLA"
      />
      <StatCard
        index={3}
        title="Tempo médio"
        value={avgHours}
        icon={Timer}
        subtitle="até decisão"
      />
      <StatCard
        index={4}
        title="Aprovados"
        value={formatNumber(data.approved)}
        icon={CheckCircle2}
        subtitle="total"
      />
      <StatCard
        index={5}
        title="Rejeitados"
        value={formatNumber(data.rejected)}
        icon={XCircle}
        subtitle="total"
      />
      <StatCard
        index={6}
        title="Executados"
        value={formatNumber(data.executed)}
        icon={CheckCircle2}
        subtitle="concluídos"
      />
      <StatCard
        index={7}
        title="Escalados"
        value={formatNumber(data.escalated)}
        icon={AlertTriangle}
        subtitle="em escalada"
      />
    </div>
  )
}

export function ApprovalsKpisPage() {
  return (
    <div className="space-y-6">
      <ApprovalsKpiSection />
    </div>
  )
}
