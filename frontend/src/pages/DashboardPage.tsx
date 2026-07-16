import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Building2, FileText, LandPlot, Map, Target, TrendingUp, Users, Wallet, Wrench } from 'lucide-react'
import { BarChart, DonutChart } from '@/components/charts/SimpleCharts'
import { PageHeader } from '@/components/common/PageHeader'
import { StatCard } from '@/components/dashboard/StatCard'
import { DashboardSkeleton } from '@/components/feedback/Skeletons'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useAuth } from '@/contexts/AuthContext'
import { formatMoney } from '@/lib/sale-utils'
import { formatNumber } from '@/lib/utils'
import { dashboardService } from '@/services/resources'
import { financeService } from '@/services/finance'
import { PERMISSIONS } from '@/types/auth'

export function DashboardPage() {
  const { user, role, hasPermission } = useAuth()
  const isPersonalScope = role === 'comercial'

  const { data, isLoading } = useQuery({
    queryKey: ['dashboard', 'stats'],
    queryFn: () => dashboardService.getStats(),
  })

  const canLoadCompanyFinance =
    !isPersonalScope && hasPermission(PERMISSIONS.RECEIVABLES_VIEW)

  const { data: finance } = useQuery({
    queryKey: ['finance', 'dashboard'],
    queryFn: () => financeService.getDashboard(),
    enabled: canLoadCompanyFinance,
    retry: false,
  })

  const firstName = user?.full_name?.split(' ')[0] ?? 'utilizador'
  const personal = isPersonalScope || data?.scope === 'own'
  const label = (mine: string, company: string) => (personal ? mine : company)

  return (
    <div className="page-stack">
      <PageHeader
        title={`Bem-vindo, ${firstName}`}
        description={
          personal
            ? 'Resumo da sua carteira comercial.'
            : 'Resumo operacional do FGLC ERP.'
        }
      />

      {isLoading || !data ? (
        <DashboardSkeleton />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              index={0}
              title={label('Meus negócios', 'Negócios activos')}
              value={formatNumber(data.active_deals_count)}
              icon={TrendingUp}
              subtitle={personal ? 'na minha carteira' : 'em pipeline'}
            />
            <StatCard
              index={1}
              title={label('Meus leads', 'Leads')}
              value={formatNumber(data.leads_count)}
              icon={Target}
              subtitle={personal ? 'atribuídos a mim' : 'no CRM'}
            />
            <StatCard
              index={2}
              title={label('Meu recebido', 'Recebido')}
              value={formatMoney(data.total_received)}
              icon={Wallet}
              subtitle={personal ? 'das minhas vendas' : 'total pago'}
            />
            <StatCard
              index={3}
              title={label('Meus clientes', 'Clientes')}
              value={formatNumber(data.clients_count)}
              icon={Users}
              subtitle={personal ? 'na minha carteira' : 'na carteira'}
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {!personal && (
              <StatCard
                index={4}
                title="Empreendimentos"
                value={formatNumber(data.developments_count)}
                icon={Building2}
                subtitle="registados"
              />
            )}
            <StatCard
              index={5}
              title={label('Minhas reservas', 'Reservas activas')}
              value={formatNumber(data.active_reservations_count)}
              icon={LandPlot}
              subtitle={personal ? 'por mim' : 'lotes bloqueados'}
            />
            <StatCard
              index={6}
              title={label('Meus contratos', 'Contratos activos')}
              value={formatNumber(data.active_contracts_count)}
              icon={Building2}
              subtitle="em curso"
            />
            <StatCard
              index={7}
              title={label('Minhas prestações pendentes', 'A receber')}
              value={formatMoney(data.total_pending)}
              icon={Wallet}
              subtitle={personal ? 'das minhas vendas' : 'prestações pendentes'}
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
            <StatCard
              index={8}
              title={label('Meus serviços', 'Serviços pendentes')}
              value={formatNumber(data.pending_services_count)}
              icon={Wrench}
              subtitle="pós-venda em curso"
            />
            <StatCard
              index={9}
              title="DUAT em curso"
              value={formatNumber(data.duat_in_progress_count)}
              icon={FileText}
              subtitle="serviços activos"
            />
            <StatCard
              index={10}
              title="Documentos emitidos"
              value={formatNumber(data.documentation_issued_count)}
              icon={FileText}
              subtitle="documentação comercial"
            />
            <StatCard
              index={11}
              title="Documentos pendentes"
              value={formatNumber(data.documentation_pending_count)}
              icon={FileText}
              subtitle="por emitir"
            />
            <StatCard
              index={12}
              title={label('Minha receita pós-venda', 'Receita pós-venda')}
              value={formatMoney(data.post_sale_revenue)}
              icon={Wallet}
              subtitle="serviços administrativos"
            />
          </div>

          {!personal && (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-5">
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
                  <CardTitle>Lotes reservados</CardTitle>
                  <CardDescription>Em negociação</CardDescription>
                </CardHeader>
                <CardContent>
                  <p className="text-3xl font-bold">{formatNumber(data.lots_reserved)}</p>
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <CardTitle>Em pagamento</CardTitle>
                  <CardDescription>Contratos activos</CardDescription>
                </CardHeader>
                <CardContent>
                  <p className="text-3xl font-bold">{formatNumber(data.lots_in_payment ?? 0)}</p>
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
                <CardHeader className="flex flex-row items-center justify-between space-y-0">
                  <div>
                    <CardTitle>Mapa operacional</CardTitle>
                    <CardDescription>Interface GIS integrada ao ERP</CardDescription>
                  </div>
                  <Map className="h-5 w-5 text-muted-foreground" />
                </CardHeader>
                <CardContent>
                  <Link
                    to="/map"
                    className="text-sm font-medium text-primary underline-offset-4 hover:underline"
                  >
                    Abrir mapa dos empreendimentos →
                  </Link>
                </CardContent>
              </Card>
            </div>
          )}

          {personal ? (
            <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle>Meu fluxo financeiro</CardTitle>
                  <CardDescription>Recebido vs pendente das minhas vendas</CardDescription>
                </CardHeader>
                <CardContent>
                  <BarChart
                    data={[
                      { label: 'Recebido', value: Number(data.total_received), color: 'hsl(142 72% 33%)' },
                      { label: 'A receber', value: Number(data.total_pending), color: 'hsl(38 92% 50%)' },
                    ]}
                    valueFormatter={(v) => formatMoney(v)}
                  />
                </CardContent>
              </Card>
              <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0">
                  <div>
                    <CardTitle>Mapa operacional</CardTitle>
                    <CardDescription>Consulte lotes disponíveis para venda</CardDescription>
                  </div>
                  <Map className="h-5 w-5 text-muted-foreground" />
                </CardHeader>
                <CardContent>
                  <Link
                    to="/map"
                    className="text-sm font-medium text-primary underline-offset-4 hover:underline"
                  >
                    Abrir mapa →
                  </Link>
                </CardContent>
              </Card>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle>Distribuição de lotes</CardTitle>
                  <CardDescription>Estados comerciais em tempo real</CardDescription>
                </CardHeader>
                <CardContent>
                  <DonutChart
                    data={[
                      { label: 'Disponíveis', value: data.lots_available, color: 'hsl(142 72% 33%)' },
                      { label: 'Reservados', value: data.lots_reserved, color: 'hsl(38 92% 50%)' },
                      { label: 'Em pagamento', value: data.lots_in_payment ?? 0, color: 'hsl(217 91% 50%)' },
                      { label: 'Vendidos', value: data.lots_sold, color: 'hsl(0 72% 51%)' },
                    ]}
                    valueFormatter={(v) => formatNumber(v)}
                  />
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Fluxo financeiro</CardTitle>
                  <CardDescription>Recebido vs pendente (prestações activas)</CardDescription>
                </CardHeader>
                <CardContent>
                  <BarChart
                    data={[
                      { label: 'Recebido', value: Number(data.total_received), color: 'hsl(142 72% 33%)' },
                      { label: 'A receber', value: Number(data.total_pending), color: 'hsl(38 92% 50%)' },
                    ]}
                    valueFormatter={(v) => formatMoney(v)}
                  />
                </CardContent>
              </Card>
            </div>
          )}

          {finance && !personal && (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard
                index={13}
                title="Contratos (financeiro)"
                value={formatNumber(finance.active_contracts_count)}
                icon={FileText}
                subtitle="activos no motor"
              />
              <StatCard
                index={14}
                title="Valor contratado"
                value={formatMoney(finance.total_contracted)}
                icon={Wallet}
                subtitle="carteira total"
              />
              <StatCard
                index={15}
                title="Em dívida"
                value={formatMoney(finance.total_outstanding)}
                icon={Wallet}
                subtitle="saldo em aberto"
              />
              <StatCard
                index={16}
                title="Prestações em atraso"
                value={formatNumber(finance.overdue_installments_count)}
                icon={TrendingUp}
                subtitle={
                  Number(finance.total_penalties) > 0
                    ? `multas ${formatMoney(finance.total_penalties)}`
                    : 'sem multas'
                }
              />
            </div>
          )}

          {data.deals_by_state.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>{personal ? 'Meu pipeline' : 'Pipeline de negócios'}</CardTitle>
                <CardDescription>Distribuição por estado do workflow</CardDescription>
              </CardHeader>
              <CardContent>
                <BarChart
                  data={data.deals_by_state.map((item) => ({
                    label: item.label,
                    value: item.count,
                  }))}
                  height={260}
                />
              </CardContent>
            </Card>
          )}

          {!personal && (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
              <Card>
                <CardHeader>
                  <CardTitle>Total de lotes</CardTitle>
                  <CardDescription>Parcelamento oficial activo</CardDescription>
                </CardHeader>
                <CardContent>
                  <p className="text-3xl font-bold">{formatNumber(data.lots_total)}</p>
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <CardTitle>Utilizadores activos</CardTitle>
                  <CardDescription>Equipa com acesso ao ERP</CardDescription>
                </CardHeader>
                <CardContent>
                  <p className="text-3xl font-bold">{formatNumber(data.users_count)}</p>
                </CardContent>
              </Card>
              <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0">
                  <div>
                    <CardTitle>Mapa operacional</CardTitle>
                    <CardDescription>759 lotes com polígonos oficiais</CardDescription>
                  </div>
                  <Map className="h-5 w-5 text-muted-foreground" />
                </CardHeader>
                <CardContent>
                  <Link
                    to="/map"
                    className="text-sm font-medium text-primary underline-offset-4 hover:underline"
                  >
                    Abrir mapa →
                  </Link>
                </CardContent>
              </Card>
            </div>
          )}
        </>
      )}
    </div>
  )
}
