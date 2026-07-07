import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ExternalLink } from 'lucide-react'
import { SalePaymentList } from '@/components/sales/SalePaymentList'
import { SaleFinancialSummary } from '@/components/sales/SaleFinancialSummary'
import { WorkflowStateBadge } from '@/components/workflow/WorkflowTimeline'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { formatMoney, paymentLabel } from '@/lib/sale-utils'
import { LEAD_ORIGIN_LABELS, LEAD_STATUS_LABELS } from '@/types/crm'
import type { Lead } from '@/types/crm'
import type { Client } from '@/types/client'
import type { Development } from '@/types/development'
import type { DemoFlowStepId } from '@/types/demo'
import type { Lot } from '@/types/lot'
import type { Reservation } from '@/types/reservation'
import type { SaleDetail } from '@/types/sales'
import { LOT_STATUS_LABELS } from '@/types/lot'

function Field({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="space-y-1">
      <dt className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{label}</dt>
      <dd className="text-sm text-foreground">{value ?? '—'}</dd>
    </div>
  )
}

function ModuleLink({ to, label }: { to: string; label: string }) {
  return (
    <Button variant="outline" size="sm" asChild>
      <Link to={to}>
        {label}
        <ExternalLink className="ml-2 h-3.5 w-3.5" />
      </Link>
    </Button>
  )
}

function EmptyStep({ title, description }: { title: string; description: string }) {
  return (
    <div className="rounded-lg border border-dashed bg-muted/30 px-4 py-8 text-center">
      <p className="text-sm font-medium text-foreground">{title}</p>
      <p className="mt-1 text-sm text-muted-foreground">{description}</p>
    </div>
  )
}

interface DemoStepPanelProps {
  step: DemoFlowStepId
  sale: SaleDetail | undefined
  lead: Lead | undefined
  client: Client | undefined
  lot: Lot | undefined
  reservation: Reservation | undefined
  development: Development | undefined
  loading: boolean
}

export function DemoStepPanel({
  step,
  sale,
  lead,
  client,
  lot,
  reservation,
  development,
  loading,
}: DemoStepPanelProps) {
  if (loading) {
    return <p className="text-sm text-muted-foreground">A carregar dados…</p>
  }

  if (!sale) {
    return (
      <EmptyStep
        title="Seleccione um cenário"
        description="Escolha um negócio de demonstração da Vila Cumbula para percorrer o fluxo."
      />
    )
  }

  const workflow = sale.workflow
  const workflowId = workflow.id

  switch (step) {
    case 'lead':
      if (!lead) {
        return (
          <EmptyStep
            title="Lead não associado"
            description="Este negócio ainda não tem lead ligado. Experimente outro cenário."
          />
        )
      }
      return (
        <Card>
          <CardHeader className="flex flex-row items-start justify-between gap-4">
            <div>
              <CardTitle className="text-base">{lead.lead_number}</CardTitle>
              <CardDescription>Prospecto comercial — origem e interesse</CardDescription>
            </div>
            <ModuleLink to="/crm/leads" label="Abrir Leads" />
          </CardHeader>
          <CardContent>
            <dl className="grid gap-4 sm:grid-cols-2">
              <Field label="Nome" value={lead.full_name} />
              <Field
                label="Estado"
                value={
                  <Badge variant="secondary">
                    {LEAD_STATUS_LABELS[lead.status] ?? lead.status}
                  </Badge>
                }
              />
              <Field label="E-mail" value={lead.email} />
              <Field label="Telefone" value={lead.phone} />
              <Field label="Origem" value={LEAD_ORIGIN_LABELS[lead.origin] ?? lead.origin} />
              <Field label="Orçamento" value={lead.budget ? formatMoney(lead.budget) : null} />
              <Field label="Interesse" value={lead.interest} />
              <Field label="Empreendimento" value={lead.development_name ?? development?.name} />
              <Field label="Notas" value={lead.notes} />
            </dl>
          </CardContent>
        </Card>
      )

    case 'client':
      if (!client) {
        return (
          <EmptyStep
            title="Cliente ainda não convertido"
            description="O lead deste cenário ainda não foi convertido em cliente."
          />
        )
      }
      return (
        <Card>
          <CardHeader className="flex flex-row items-start justify-between gap-4">
            <div>
              <CardTitle className="text-base">{client.client_number}</CardTitle>
              <CardDescription>Ficha de cliente após conversão do lead</CardDescription>
            </div>
            <ModuleLink to="/clients" label="Abrir Clientes" />
          </CardHeader>
          <CardContent>
            <dl className="grid gap-4 sm:grid-cols-2">
              <Field label="Nome" value={client.full_name} />
              <Field
                label="Documento"
                value={
                  client.document_number
                    ? `${client.document_type ?? ''} ${client.document_number}`.trim()
                    : null
                }
              />
              <Field label="NIF" value={client.tax_number} />
              <Field label="E-mail" value={client.email} />
              <Field label="Telefone" value={client.phone} />
              <Field
                label="Morada"
                value={[client.address, client.city, client.province].filter(Boolean).join(', ')}
              />
              <Field label="Notas" value={client.notes} />
            </dl>
          </CardContent>
        </Card>
      )

    case 'deal':
      return (
        <Card>
          <CardHeader className="flex flex-row items-start justify-between gap-4">
            <div>
              <CardTitle className="text-base">{workflow.reference_number}</CardTitle>
              <CardDescription>Negócio — workflow de venda de lote</CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <WorkflowStateBadge
                state={workflow.current_state}
                label={workflow.current_state_label}
              />
              <ModuleLink to={`/sales/${workflowId}`} label="Abrir Negócio" />
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <dl className="grid gap-4 sm:grid-cols-2">
              <Field label="Estado actual" value={workflow.current_state_label} />
              <Field label="Tipo" value={workflow.workflow_type} />
              <Field label="Cliente" value={client?.full_name ?? sale.workflow.client_id} />
              <Field
                label="Lote"
                value={
                  lot
                    ? `${lot.registry_number ?? lot.lot_number} (${lot.block ?? '—'})`
                    : workflow.lot_id
                }
              />
              <Field label="Empreendimento" value={development?.name ?? lot?.development_name} />
              <Field
                label="Concluído em"
                value={
                  workflow.completed_at
                    ? new Date(workflow.completed_at).toLocaleString('pt-PT')
                    : 'Em curso'
                }
              />
            </dl>
            {workflow.transitions.length > 0 && (
              <div>
                <p className="mb-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">
                  Histórico de transições
                </p>
                <ol className="space-y-2 border-l-2 border-border pl-4">
                  {workflow.transitions.map((t) => (
                    <li key={t.id} className="text-sm">
                      <span className="font-medium">{t.from_state}</span>
                      <span className="text-muted-foreground"> → </span>
                      <span className="font-medium">{t.to_state}</span>
                      <span className="ml-2 text-xs text-muted-foreground">
                        {new Date(t.transitioned_at).toLocaleDateString('pt-PT')}
                      </span>
                    </li>
                  ))}
                </ol>
              </div>
            )}
          </CardContent>
        </Card>
      )

    case 'reservation':
      if (!reservation) {
        return (
          <EmptyStep
            title="Sem reserva formal"
            description="Neste cenário a venda avançou sem reserva separada (ex.: venda à vista). Seleccione WF-2026-0003 para ver uma reserva activa."
          />
        )
      }
      return (
        <Card>
          <CardHeader className="flex flex-row items-start justify-between gap-4">
            <div>
              <CardTitle className="text-base">{reservation.reservation_number}</CardTitle>
              <CardDescription>Bloqueio temporário do lote para o cliente</CardDescription>
            </div>
            <ModuleLink to="/reservations" label="Abrir Reservas" />
          </CardHeader>
          <CardContent>
            <dl className="grid gap-4 sm:grid-cols-2">
              <Field
                label="Estado"
                value={
                  <Badge variant={reservation.status === 'active' ? 'default' : 'secondary'}>
                    {reservation.status === 'active' ? 'Activa' : reservation.status}
                  </Badge>
                }
              />
              <Field label="Cliente" value={reservation.client_name ?? client?.full_name} />
              <Field label="Lote" value={reservation.lot_number ?? lot?.lot_number} />
              <Field label="Negócio" value={reservation.workflow_instance_id ? workflow.reference_number : 'Avulsa'} />
              <Field
                label="Válida até"
                value={
                  reservation.valid_until
                    ? new Date(reservation.valid_until).toLocaleDateString('pt-PT')
                    : null
                }
              />
              <Field label="Notas" value={reservation.notes} />
            </dl>
          </CardContent>
        </Card>
      )

    case 'contract':
      if (!sale.contract) {
        return (
          <EmptyStep
            title="Contrato ainda não emitido"
            description="O negócio está em fase de reserva. Seleccione WF-2026-0001 ou WF-2026-0002 para ver contratos."
          />
        )
      }
      return (
        <Card>
          <CardHeader className="flex flex-row items-start justify-between gap-4">
            <div>
              <CardTitle className="text-base">{sale.contract.contract_number}</CardTitle>
              <CardDescription>Contrato de compra e venda do lote</CardDescription>
            </div>
            <ModuleLink to={`/sales/${workflowId}`} label="Ver no Negócio" />
          </CardHeader>
          <CardContent>
            <dl className="grid gap-4 sm:grid-cols-2">
              <Field
                label="Modalidade"
                value={sale.contract.sale_modality === 'cash' ? 'À vista' : 'A prestações'}
              />
              <Field
                label="Estado"
                value={<Badge variant="secondary">{sale.contract.status}</Badge>}
              />
              <Field label="Valor total" value={formatMoney(sale.contract.total_amount)} />
              <Field label="Entrada" value={formatMoney(sale.contract.down_payment)} />
              <Field label="Prestações" value={String(sale.contract.installment_count)} />
              <Field
                label="Data"
                value={new Date(sale.contract.contract_date).toLocaleDateString('pt-PT')}
              />
              <Field
                label="Assinado em"
                value={
                  sale.contract.signed_at
                    ? new Date(sale.contract.signed_at).toLocaleDateString('pt-PT')
                    : null
                }
              />
            </dl>
          </CardContent>
        </Card>
      )

    case 'payment':
      if (!sale.contract?.payments?.length) {
        return (
          <EmptyStep
            title="Sem pagamentos registados"
            description="Ainda não há prestações ou entrada associada a este negócio."
          />
        )
      }
      return (
        <Card>
          <CardHeader className="flex flex-row items-start justify-between gap-4">
            <div>
              <CardTitle className="text-base">Plano de pagamentos</CardTitle>
              <CardDescription>
                {sale.contract.payments.filter((p) => p.status === 'paid').length} de{' '}
                {sale.contract.payments.length} liquidados
              </CardDescription>
            </div>
            <ModuleLink to={`/sales/${workflowId}`} label="Registar pagamento" />
          </CardHeader>
          <CardContent>
            <SalePaymentList payments={sale.contract.payments} />
          </CardContent>
        </Card>
      )

    case 'settlement':
      if (!sale.contract || !sale.summary) {
        return (
          <EmptyStep
            title="Quitação não iniciada"
            description="É necessário um contrato com pagamentos para acompanhar a quitação."
          />
        )
      }
      return (
        <Card>
          <CardHeader className="flex flex-row items-start justify-between gap-4">
            <div>
              <CardTitle className="text-base">Situação financeira</CardTitle>
              <CardDescription>
                {sale.summary.is_fully_paid
                  ? 'Contrato totalmente quitado'
                  : 'Quitação em curso — saldo em aberto'}
              </CardDescription>
            </div>
            <ModuleLink to="/receipts" label="Ver Recibos" />
          </CardHeader>
          <CardContent className="space-y-4">
            <SaleFinancialSummary summary={sale.summary} />
            {sale.summary.is_fully_paid ? (
              <div className="rounded-lg border border-primary/30 bg-primary/5 px-4 py-3 text-sm">
                <p className="font-medium text-foreground">Lote quitado</p>
                <p className="mt-1 text-muted-foreground">
                  Todos os pagamentos foram liquidados. O lote passa ao estado{' '}
                  <strong>{LOT_STATUS_LABELS.sold ?? 'quitado'}</strong> no parcelamento.
                </p>
              </div>
            ) : (
              <div className="rounded-lg border border-amber-500/30 bg-amber-500/5 px-4 py-3 text-sm">
                <p className="font-medium text-foreground">Quitação parcial</p>
                <p className="mt-1 text-muted-foreground">
                  Saldo em aberto: {formatMoney(sale.summary.balance)}. Próxima prestação pendente:{' '}
                  {sale.contract.payments.find((p) => p.status === 'pending')
                    ? paymentLabel(
                        sale.contract.payments.find((p) => p.status === 'pending')!
                          .installment_number,
                      )
                    : '—'}
                </p>
              </div>
            )}
          </CardContent>
        </Card>
      )

    case 'lot':
      if (!lot) {
        return (
          <EmptyStep
            title="Lote não associado"
            description="Este negócio ainda não tem lote definido."
          />
        )
      }
      return (
        <Card>
          <CardHeader className="flex flex-row items-start justify-between gap-4">
            <div>
              <CardTitle className="text-base">{lot.registry_number ?? lot.lot_number}</CardTitle>
              <CardDescription>
                {development?.name ?? lot.development_name} — Quadra {lot.block ?? '—'}
              </CardDescription>
            </div>
            <div className="flex flex-wrap gap-2">
              <ModuleLink to="/lots" label="Lista de Lotes" />
              <ModuleLink to="/map" label="Ver no Mapa GIS" />
            </div>
          </CardHeader>
          <CardContent>
            <dl className="grid gap-4 sm:grid-cols-2">
              <Field label="Número" value={lot.lot_number} />
              <Field label="Quadra" value={lot.block} />
              <Field
                label="Estado"
                value={
                  <Badge variant="secondary">{LOT_STATUS_LABELS[lot.status] ?? lot.status}</Badge>
                }
              />
              <Field label="Área" value={`${lot.area} m²`} />
              <Field label="Preço base" value={formatMoney(lot.price)} />
              <Field label="Tipo" value={lot.lot_type} />
              <Field
                label="Geometria GIS"
                value={lot.coordinates ? 'Polígono definido no mapa' : 'Sem geometria'}
              />
              <Field label="Notas" value={lot.notes} />
            </dl>
          </CardContent>
        </Card>
      )

    default:
      return null
  }
}
