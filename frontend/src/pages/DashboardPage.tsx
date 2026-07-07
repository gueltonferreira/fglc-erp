import { useQuery } from '@tanstack/react-query'
import { Building2, LandPlot, Target, TrendingUp, Users, Wallet } from 'lucide-react'
import { PageHeader } from '@/components/common/PageHeader'
import { StatCard } from '@/components/dashboard/StatCard'
import { DashboardSkeleton } from '@/components/feedback/Skeletons'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useAuth } from '@/contexts/AuthContext'
import { formatMoney } from '@/lib/sale-utils'
import { formatNumber } from '@/lib/utils'
import { dashboardService } from '@/services/resources'

export function DashboardPage() {
  const { user } = useAuth()
  const { data, isLoading } = useQuery({
    queryKey: ['dashboard', 'stats'],
    queryFn: () => dashboardService.getStats(),
  })

  const firstName = user?.full_name?.split(' ')[0] ?? 'utilizador'

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Bem-vindo, ${firstName}`}
        description="Resumo operacional do FGLC ERP."
      />

      {isLoading || !data ? (
        <DashboardSkeleton />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              index={0}
              title="Negócios activos"
              value={formatNumber(data.active_deals_count)}
              icon={TrendingUp}
              subtitle="em pipeline"
            />
            <StatCard
              index={1}
              title="Leads"
              value={formatNumber(data.leads_count)}
              icon={Target}
              subtitle="no CRM"
            />
            <StatCard
              index={2}
              title="Recebido"
              value={formatMoney(data.total_received)}
              icon={Wallet}
              subtitle="total pago"
            />
            <StatCard
              index={3}
              title="Clientes"
              value={formatNumber(data.clients_count)}
              icon={Users}
              subtitle="na carteira"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              index={4}
              title="Empreendimentos"
              value={formatNumber(data.developments_count)}
              icon={Building2}
              subtitle="registados"
            />
            <StatCard
              index={5}
              title="Reservas activas"
              value={formatNumber(data.active_reservations_count)}
              icon={LandPlot}
              subtitle="lotes bloqueados"
            />
            <StatCard
              index={6}
              title="Contratos activos"
              value={formatNumber(data.active_contracts_count)}
              icon={Building2}
              subtitle="em curso"
            />
            <StatCard
              index={7}
              title="A receber"
              value={formatMoney(data.total_pending)}
              icon={Wallet}
              subtitle="prestações pendentes"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <Card>
              <CardHeader>
                <CardTitle>Lotes disponíveis</CardTitle>
                <CardDescription>Prontos para comercialização</CardDescription>
              </CardHeader>
              <CardContent>
                <p className="text-3xl font-bold">{formatNumber(data.lots_available)}</p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Lotes vendidos</CardTitle>
                <CardDescription>Estado comercial fechado</CardDescription>
              </CardHeader>
              <CardContent>
                <p className="text-3xl font-bold">{formatNumber(data.lots_sold)}</p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Lotes reservados</CardTitle>
                <CardDescription>Em negociação</CardDescription>
              </CardHeader>
              <CardContent>
                <p className="text-3xl font-bold">{formatNumber(data.lots_reserved)}</p>
              </CardContent>
            </Card>
          </div>

          {data.deals_by_state.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Pipeline de negócios</CardTitle>
                <CardDescription>Distribuição por estado do workflow</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
                  {data.deals_by_state.map((item) => (
                    <div key={item.state} className="rounded-lg border p-3">
                      <p className="text-2xl font-bold">{formatNumber(item.count)}</p>
                      <p className="text-xs text-muted-foreground">{item.label}</p>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          )}
        </>
      )}
    </div>
  )
}
