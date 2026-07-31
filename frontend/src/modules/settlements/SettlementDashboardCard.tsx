import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { AlertTriangle } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { useAuth } from '@/contexts/AuthContext'
import { formatMoney } from '@/lib/sale-utils'
import { settlementService } from '@/services/settlements'
import { PERMISSIONS } from '@/types/auth'

interface SettlementDashboardCardProps {
  developmentId: string
  developmentName: string
}

export function SettlementDashboardCard({
  developmentId,
  developmentName,
}: SettlementDashboardCardProps) {
  const { hasPermission } = useAuth()
  const canView = hasPermission(PERMISSIONS.SETTLEMENTS_VIEW)

  const { data } = useQuery({
    queryKey: ['settlements-dashboard', developmentId],
    queryFn: () => settlementService.getDevelopmentSummary(developmentId),
    enabled: canView && !!developmentId,
  })

  if (!canView || !data || data.obligations_count === 0) {
    return null
  }

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-base">Liquidações do Empreendimento</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="rounded-lg border p-3">
          <p className="font-medium">{developmentName}</p>
          <p className="text-xs text-muted-foreground">
            {data.obligations_count} obrigação(ões) de liquidação
          </p>
          <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Stat label="Total devido" value={formatMoney(data.total_due)} />
            <Stat label="Pago" value={formatMoney(data.total_paid)} />
            <Stat label="Em dívida" value={formatMoney(data.outstanding)} />
            <Stat
              label="Em atraso"
              value={String(data.overdue_count)}
              alert={data.overdue_count > 0}
            />
          </div>
        </div>
        <Link
          to="/admin/settlements"
          className="text-sm font-medium text-primary underline-offset-4 hover:underline"
        >
          Gerir liquidações →
        </Link>
      </CardContent>
    </Card>
  )
}

function Stat({
  label,
  value,
  alert,
}: {
  label: string
  value: string
  alert?: boolean
}) {
  return (
    <div>
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className={`text-sm font-semibold ${alert ? 'text-destructive' : ''}`}>
        {alert && <AlertTriangle className="mr-1 inline h-3 w-3" />}
        {value}
      </p>
    </div>
  )
}
