import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import {
  BookOpen,
  CreditCard,
  ExternalLink,
  FileText,
  HandCoins,
  History,
  Landmark,
  MapPin,
  StickyNote,
  UserRound,
  Wallet,
  X,
} from 'lucide-react'
import { LotInfoCard } from '@/components/lots/LotInfoCard'
import { Can } from '@/components/auth/Can'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Separator } from '@/components/ui/separator'
import { GIS_STATUS_LABELS, workflowStatusHint } from '@/modules/gis/theme/status-theme'
import type { GisLotDossier, GisLotObject } from '@/modules/gis/types/gis'
import { formatLotDimensionLine } from '@/lib/lot-utils'
import { formatDateTime } from '@/lib/locale'
import { formatMoney, paymentLabel } from '@/lib/sale-utils'
import { PERMISSIONS } from '@/types/auth'

interface LotMapSidePanelProps {
  lot: GisLotObject | null
  dossier: GisLotDossier | null
  loading?: boolean
  onClose: () => void
}

export function LotMapSidePanel({ lot, dossier, loading, onClose }: LotMapSidePanelProps) {
  if (!lot && !loading) {
    return (
      <div className="flex h-full items-center justify-center p-6 text-center text-sm text-muted-foreground">
        Clique num polígono do mapa para abrir a ficha operacional do lote (dados do ERP).
      </div>
    )
  }

  const data = dossier ?? lotToPreview(lot)
  const primaryContract = dossier?.contracts[0]
  const workflowHint = dossier ? workflowStatusHint(dossier.workflow_state, dossier.status) : null

  return (
    <div className="flex h-full flex-col bg-background">
      <div className="flex items-center justify-between border-b p-4">
        <div>
          <h2 className="font-semibold">Interface operacional</h2>
          <p className="text-xs text-muted-foreground">lot_id · sincronização automática</p>
        </div>
        <Button variant="ghost" size="icon" onClick={onClose} aria-label="Fechar painel">
          <X className="h-4 w-4" />
        </Button>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        {loading && !dossier && (
          <p className="text-sm text-muted-foreground">A carregar dados do ERP…</p>
        )}

        {data && (
          <>
            <LotInfoCard
              lot={{
                lot_number: data.lot_number,
                registry_number: data.code ?? undefined,
                development_name: dossier?.development_name ?? undefined,
                width: data.width ?? undefined,
                length: data.length ?? undefined,
                area: data.area,
                status: data.status,
              }}
              compact
            />

            <dl className="grid grid-cols-2 gap-2 text-sm">
              <dt className="text-muted-foreground">Número</dt>
              <dd className="font-medium">{data.lot_number}</dd>
              <dt className="text-muted-foreground">Quadra</dt>
              <dd>{data.block ?? '—'}</dd>
              <dt className="text-muted-foreground">Dimensão</dt>
              <dd>{formatLotDimensionLine(data) ?? '—'}</dd>
              <dt className="text-muted-foreground">Área</dt>
              <dd>{data.area} m²</dd>
              <dt className="text-muted-foreground">Preço</dt>
              <dd className="font-medium">
                {dossier?.price ? formatMoney(dossier.price) : lot?.price ? formatMoney(lot.price) : '—'}
              </dd>
              <dt className="text-muted-foreground">Empreendimento</dt>
              <dd>{dossier?.development_name ?? '—'}</dd>
              <dt className="text-muted-foreground">lot_id</dt>
              <dd className="col-span-1 truncate font-mono text-xs">{data.lot_id ?? lot?.id}</dd>
            </dl>

            <PanelSection title="Estado">
              <div className="flex flex-wrap gap-2">
                <Badge variant="secondary">{GIS_STATUS_LABELS[data.status] ?? data.status}</Badge>
                {workflowHint && <Badge variant="outline">{workflowHint}</Badge>}
              </div>
              {dossier?.deal?.current_state_label && (
                <p className="mt-2 text-sm text-muted-foreground">
                  Workflow: {dossier.deal.current_state_label}
                </p>
              )}
            </PanelSection>

            {dossier && (
              <>
                <PanelSection title="Ações rápidas">
                  <div className="grid gap-2">
                    <ActionLink to={`/lots/${dossier.lot_id}`} icon={ExternalLink} label="Ficha do lote" />
                    {dossier.status === 'available' && (
                      <Can permission={PERMISSIONS.WORKFLOW_SALES_CREATE}>
                        <ActionLink
                          to={`/sales/start?lot=${dossier.lot_id}`}
                          icon={Landmark}
                          label="Reservar lote"
                        />
                      </Can>
                    )}
                    {dossier.deal && (
                      <ActionLink
                        to={`/sales/${dossier.deal.id}`}
                        icon={HandCoins}
                        label="Abrir negócio / workflow"
                        hint={dossier.deal.reference_number}
                      />
                    )}
                    {primaryContract && (
                      <ActionLink
                        to={`/contracts/${primaryContract.id}`}
                        icon={FileText}
                        label="Abrir contrato"
                        hint={primaryContract.contract_number}
                      />
                    )}
                    {dossier.deal && (
                      <ActionLink
                        to={`/sales/${dossier.deal.id}#pagamentos`}
                        icon={CreditCard}
                        label="Pagamentos"
                      />
                    )}
                    {dossier.deal && (
                      <ActionLink
                        to={`/sales/${dossier.deal.id}#documentacao`}
                        icon={BookOpen}
                        label="Documentação"
                      />
                    )}
                  </div>
                </PanelSection>

                <PanelSection title="Cliente">
                  {dossier.client ? (
                    <div className="space-y-1 text-sm">
                      <p className="font-medium">{dossier.client.full_name}</p>
                      <p className="text-muted-foreground">{dossier.client.client_number}</p>
                      {dossier.client.phone && (
                        <p className="text-muted-foreground">{dossier.client.phone}</p>
                      )}
                    </div>
                  ) : (
                    <p className="text-sm text-muted-foreground">Nenhum cliente associado</p>
                  )}
                </PanelSection>

                <PanelSection title="Lead original">
                  {dossier.lead ? (
                    <div className="space-y-1 text-sm">
                      <p className="flex items-center gap-1 font-medium">
                        <UserRound className="h-4 w-4" />
                        {dossier.lead.full_name}
                      </p>
                      <p className="text-muted-foreground">{dossier.lead.lead_number}</p>
                      {dossier.lead.phone && (
                        <p className="text-muted-foreground">{dossier.lead.phone}</p>
                      )}
                    </div>
                  ) : (
                    <p className="text-sm text-muted-foreground">Sem lead associado</p>
                  )}
                </PanelSection>

                <PanelSection title="Reserva">
                  {dossier.reservation ? (
                    <div className="space-y-1 text-sm">
                      <p className="font-medium">{dossier.reservation.reservation_number}</p>
                      <p className="text-muted-foreground">Estado: {dossier.reservation.status}</p>
                      {dossier.reservation.valid_until && (
                        <p className="text-muted-foreground">
                          Válida até {dossier.reservation.valid_until}
                        </p>
                      )}
                    </div>
                  ) : (
                    <p className="text-sm text-muted-foreground">Sem reserva activa</p>
                  )}
                </PanelSection>

                {dossier.contracts.length > 0 && (
                  <PanelSection title="Contratos">
                    <ul className="space-y-2 text-sm">
                      {dossier.contracts.map((c) => (
                        <li key={c.id} className="flex justify-between gap-2">
                          <span>{c.contract_number}</span>
                          <span className="text-muted-foreground">{formatMoney(c.total_amount)}</span>
                        </li>
                      ))}
                    </ul>
                  </PanelSection>
                )}

                {dossier.payments.length > 0 && (
                  <PanelSection title="Pagamentos">
                    <ul className="max-h-36 space-y-1 overflow-y-auto text-sm">
                      {dossier.payments.map((payment) => (
                        <li key={payment.id} className="flex justify-between gap-2">
                          <span>{paymentLabel(payment.installment_number)}</span>
                          <span>
                            {formatMoney(payment.amount_paid)} / {formatMoney(payment.amount_due)}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </PanelSection>
                )}

                {dossier.balance && (
                  <PanelSection title="Saldo">
                    <div className="flex items-start gap-2 text-sm">
                      <Wallet className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" />
                      <dl className="grid flex-1 grid-cols-2 gap-1">
                        <dt className="text-muted-foreground">Total</dt>
                        <dd>{formatMoney(dossier.balance.total_due)}</dd>
                        <dt className="text-muted-foreground">Pago</dt>
                        <dd>{formatMoney(dossier.balance.total_paid)}</dd>
                        <dt className="text-muted-foreground">Em dívida</dt>
                        <dd className="font-semibold">{formatMoney(dossier.balance.outstanding)}</dd>
                      </dl>
                    </div>
                  </PanelSection>
                )}

                {dossier.documents.length > 0 && (
                  <PanelSection title="Documentos">
                    <ul className="max-h-32 space-y-1 overflow-y-auto text-sm">
                      {dossier.documents.map((doc) => (
                        <li key={doc.id}>
                          {doc.title}{' '}
                          <span className="text-muted-foreground">({doc.document_type})</span>
                        </li>
                      ))}
                    </ul>
                  </PanelSection>
                )}

                {dossier.location && (
                  <PanelSection title="Localização">
                    <div className="space-y-1 text-sm">
                      {dossier.location.label && (
                        <p className="flex items-center gap-1">
                          <MapPin className="h-4 w-4 text-muted-foreground" />
                          {dossier.location.label}
                        </p>
                      )}
                      {dossier.location.latitude != null && dossier.location.longitude != null && (
                        <p className="text-muted-foreground">
                          GPS: {dossier.location.latitude.toFixed(6)},{' '}
                          {dossier.location.longitude.toFixed(6)}
                        </p>
                      )}
                      {dossier.location.utm_easting != null &&
                        dossier.location.utm_northing != null && (
                          <p className="font-mono text-xs text-muted-foreground">
                            UTM ({dossier.location.crs ?? 'EPSG:32737'}):{' '}
                            {dossier.location.utm_easting.toFixed(2)},{' '}
                            {dossier.location.utm_northing.toFixed(2)}
                          </p>
                        )}
                    </div>
                  </PanelSection>
                )}

                {dossier.notes && (
                  <PanelSection title="Observações">
                    <p className="flex gap-2 text-sm text-muted-foreground">
                      <StickyNote className="mt-0.5 h-4 w-4 shrink-0" />
                      {dossier.notes}
                    </p>
                  </PanelSection>
                )}

                {dossier.timeline.length > 0 && (
                  <PanelSection title="Histórico">
                    <ol className="max-h-48 space-y-2 overflow-y-auto text-xs">
                      {dossier.timeline.slice(0, 12).map((event) => (
                        <li key={event.id} className="border-l-2 border-muted pl-3">
                          <p className="flex items-center gap-1 font-medium">
                            <History className="h-3 w-3" />
                            {event.action}
                          </p>
                          <p className="text-muted-foreground">{formatDateTime(event.created_at)}</p>
                          {event.user_name && (
                            <p className="text-muted-foreground">{event.user_name}</p>
                          )}
                        </li>
                      ))}
                    </ol>
                  </PanelSection>
                )}
              </>
            )}
          </>
        )}
      </div>
    </div>
  )
}

function lotToPreview(lot: GisLotObject | null) {
  if (!lot) return null
  return {
    lot_id: lot.id,
    code: lot.code,
    lot_number: lot.lot_number,
    block: lot.block,
    width: lot.width,
    length: lot.length,
    area: lot.area,
    status: lot.status,
  }
}

function PanelSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div>
      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">{title}</p>
      <Separator className="mb-2" />
      {children}
    </div>
  )
}

function ActionLink({
  to,
  icon: Icon,
  label,
  hint,
}: {
  to: string
  icon: React.ComponentType<{ className?: string }>
  label: string
  hint?: string
}) {
  return (
    <Button variant="outline" className="h-auto w-full justify-start py-2" asChild>
      <Link to={to}>
        <Icon className="mr-2 h-4 w-4 shrink-0" />
        <span className="flex flex-col items-start text-left">
          <span>{label}</span>
          {hint && <span className="text-xs font-normal text-muted-foreground">{hint}</span>}
        </span>
      </Link>
    </Button>
  )
}
