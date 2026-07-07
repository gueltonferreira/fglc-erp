import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { DemoFlowNav } from '@/components/demo/DemoFlowNav'
import { DemoStepPanel } from '@/components/demo/DemoStepPanel'
import { PageHeader } from '@/components/common/PageHeader'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { cn } from '@/lib/utils'
import { leadService } from '@/services/crm'
import { clientService, developmentService, lotService } from '@/services/resources'
import { reservationService } from '@/services/reservations'
import { salesService } from '@/services/sales'
import {
  DEMO_FLOW_STEPS,
  DEMO_SCENARIO_HINTS,
  type DemoFlowStepId,
} from '@/types/demo'
import type { SaleListItem } from '@/types/sales'

function stepHasData(
  step: DemoFlowStepId,
  sale: { contract: { payments: { length: number } } | null; summary: { is_fully_paid: boolean } | null } | undefined,
  reservation: unknown,
  workflow: { lead_id: string | null; client_id: string | null; lot_id: string | null } | undefined,
): boolean {
  if (!workflow) return false
  switch (step) {
    case 'lead':
      return !!workflow.lead_id
    case 'client':
      return !!workflow.client_id
    case 'deal':
      return true
    case 'reservation':
      return !!reservation
    case 'contract':
      return !!sale?.contract
    case 'payment':
      return (sale?.contract?.payments?.length ?? 0) > 0
    case 'settlement':
      return !!sale?.contract && !!sale?.summary
    case 'lot':
      return !!workflow.lot_id
    default:
      return false
  }
}

export function DemoPage() {
  const [selectedDealId, setSelectedDealId] = useState<string | null>(null)
  const [activeStep, setActiveStep] = useState<DemoFlowStepId>('lead')

  const { data: dealsData, isLoading: dealsLoading } = useQuery({
    queryKey: ['demo', 'deals'],
    queryFn: () => salesService.list({ search: 'WF-2026', limit: 10 }),
  })

  const scenarios = useMemo(() => {
    const items = dealsData?.items ?? []
    return [...items].sort((a, b) => a.reference_number.localeCompare(b.reference_number))
  }, [dealsData])

  const selectedDeal =
    scenarios.find((d) => d.id === selectedDealId) ?? scenarios[0] ?? null

  const effectiveDealId = selectedDeal?.id ?? null

  const { data: saleDetail, isLoading: saleLoading } = useQuery({
    queryKey: ['demo', 'sale', effectiveDealId],
    queryFn: () => salesService.get(effectiveDealId!),
    enabled: !!effectiveDealId,
  })

  const workflow = saleDetail?.workflow

  const { data: reservationsData } = useQuery({
    queryKey: ['demo', 'reservations'],
    queryFn: () => reservationService.list({ limit: 50 }),
  })

  const reservation = useMemo(() => {
    if (!effectiveDealId) return undefined
    return reservationsData?.items.find((r) => r.workflow_instance_id === effectiveDealId)
  }, [reservationsData, effectiveDealId])

  const { data: lead, isLoading: leadLoading } = useQuery({
    queryKey: ['demo', 'lead', workflow?.lead_id],
    queryFn: () => leadService.get(workflow!.lead_id!),
    enabled: !!workflow?.lead_id,
  })

  const { data: client, isLoading: clientLoading } = useQuery({
    queryKey: ['demo', 'client', workflow?.client_id],
    queryFn: () => clientService.get(workflow!.client_id!),
    enabled: !!workflow?.client_id,
  })

  const { data: lot, isLoading: lotLoading } = useQuery({
    queryKey: ['demo', 'lot', workflow?.lot_id],
    queryFn: () => lotService.get(workflow!.lot_id!),
    enabled: !!workflow?.lot_id,
  })

  const { data: development } = useQuery({
    queryKey: ['demo', 'development', workflow?.development_id],
    queryFn: () => developmentService.get(workflow!.development_id!),
    enabled: !!workflow?.development_id,
  })

  const stepLoading =
    saleLoading ||
    (activeStep === 'lead' && leadLoading) ||
    (activeStep === 'client' && clientLoading) ||
    (activeStep === 'lot' && lotLoading)

  const handleSelectScenario = (deal: SaleListItem) => {
    setSelectedDealId(deal.id)
    setActiveStep('lead')
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Demo"
        description="Fluxo completo de venda na Vila Cumbula — dados reais do seed de demonstração. Navegue por cada etapa do processo."
      />

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Cenários de demonstração</CardTitle>
          <CardDescription>
            Três negócios reais criados pelo seed — seleccione um para percorrer o fluxo
          </CardDescription>
        </CardHeader>
        <CardContent>
          {dealsLoading ? (
            <p className="text-sm text-muted-foreground">A carregar cenários…</p>
          ) : scenarios.length === 0 ? (
            <p className="text-sm text-destructive">
              Nenhum negócio de demonstração encontrado. Execute{' '}
              <code className="rounded bg-muted px-1">python -m app.scripts.seed_demo</code> no
              backend.
            </p>
          ) : (
            <div className="grid gap-3 md:grid-cols-3">
              {scenarios.map((deal) => {
                const isSelected = deal.id === (selectedDealId ?? scenarios[0]?.id)
                return (
                  <button
                    key={deal.id}
                    type="button"
                    onClick={() => handleSelectScenario(deal)}
                    className={cn(
                      'rounded-lg border p-4 text-left transition-colors',
                      isSelected
                        ? 'border-primary bg-primary/5 ring-1 ring-primary'
                        : 'border-border hover:border-primary/40 hover:bg-muted/40',
                    )}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="font-semibold text-foreground">{deal.reference_number}</span>
                      <Badge variant="secondary" className="shrink-0 text-xs">
                        {deal.current_state_label}
                      </Badge>
                    </div>
                    <p className="mt-1 text-sm font-medium text-foreground">
                      {deal.client_name ?? '—'}
                    </p>
                    <p className="mt-2 text-xs text-muted-foreground">
                      {DEMO_SCENARIO_HINTS[deal.reference_number] ??
                        `${deal.lot_number ?? '—'} · ${deal.development_name ?? 'Vila Cumbula'}`}
                    </p>
                  </button>
                )
              })}
            </div>
          )}
        </CardContent>
      </Card>

      {scenarios.length > 0 && (
        <div className="grid gap-6 lg:grid-cols-[minmax(220px,280px)_1fr]">
          <Card className="h-fit lg:sticky lg:top-4">
            <CardHeader className="pb-3">
              <CardTitle className="text-base">Fluxo</CardTitle>
              <CardDescription>Lead → Cliente → … → Lote</CardDescription>
            </CardHeader>
            <CardContent>
              <DemoFlowNav
                steps={DEMO_FLOW_STEPS}
                activeStep={activeStep}
                onStepChange={setActiveStep}
                stepAvailable={(step) =>
                  stepHasData(step, saleDetail, reservation, workflow)
                }
              />
            </CardContent>
          </Card>

          <div>
            <DemoStepPanel
              step={activeStep}
              sale={saleDetail}
              lead={lead}
              client={client}
              lot={lot}
              reservation={reservation}
              development={development}
              loading={stepLoading}
            />
          </div>
        </div>
      )}
    </div>
  )
}
