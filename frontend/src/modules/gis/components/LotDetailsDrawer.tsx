import { Link } from 'react-router-dom'
import { X } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Separator } from '@/components/ui/separator'
import { GIS_STATUS_LABELS } from '@/modules/gis/theme/status-theme'
import type { GisLotDossier } from '@/modules/gis/types/gis'
import { formatMoney } from '@/lib/sale-utils'

interface LotDetailsDrawerProps {
  dossier: GisLotDossier | null
  loading?: boolean
  onClose: () => void
}

export function LotDetailsDrawer({ dossier, loading, onClose }: LotDetailsDrawerProps) {
  if (!dossier && !loading) return null

  return (
    <div className="flex h-full flex-col border-l bg-background shadow-xl">
      <div className="flex items-center justify-between border-b p-4">
        <div>
          <h2 className="font-semibold">Dossiê Digital</h2>
          {dossier && (
            <p className="text-sm text-muted-foreground">
              {dossier.code ?? dossier.lot_number}
              {dossier.block ? ` · Quadra ${dossier.block}` : ''}
            </p>
          )}
        </div>
        <Button variant="ghost" size="icon" onClick={onClose}>
          <X className="h-4 w-4" />
        </Button>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {loading && <p className="text-sm text-muted-foreground">A carregar dossiê…</p>}

        {dossier && (
          <>
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm">Lote</CardTitle>
              </CardHeader>
              <CardContent className="space-y-1 text-sm">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Estado</span>
                  <Badge variant="secondary">
                    {GIS_STATUS_LABELS[dossier.status] ?? dossier.status}
                  </Badge>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Área</span>
                  <span>{dossier.area} m²</span>
                </div>
              </CardContent>
            </Card>

            <Section title="Cliente">
              {dossier.client ? (
                <div className="text-sm space-y-1">
                  <p className="font-medium">{dossier.client.full_name}</p>
                  <p className="text-muted-foreground">{dossier.client.client_number}</p>
                  {dossier.client.phone && <p>{dossier.client.phone}</p>}
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">Sem cliente associado</p>
              )}
            </Section>

            <Section title="Negócio">
              {dossier.deal ? (
                <div className="text-sm space-y-2">
                  <p className="font-medium">{dossier.deal.reference_number}</p>
                  <p className="text-muted-foreground">
                    {dossier.deal.current_state_label ?? dossier.deal.current_state}
                  </p>
                  <Button variant="outline" size="sm" asChild>
                    <Link to={`/sales/${dossier.deal.id}`}>Abrir negócio</Link>
                  </Button>
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">Sem negócio activo</p>
              )}
            </Section>

            <Section title="Workflow">
              <p className="text-sm">
                {dossier.workflow_state ?? '—'}
              </p>
            </Section>

            <Section title="Contratos">
              {dossier.contracts.length === 0 ? (
                <p className="text-sm text-muted-foreground">Nenhum contrato</p>
              ) : (
                <ul className="space-y-2 text-sm">
                  {dossier.contracts.map((c) => (
                    <li key={c.id} className="rounded border p-2">
                      <p className="font-medium">{c.contract_number}</p>
                      <p className="text-muted-foreground">
                        {formatMoney(c.total_amount)} · {c.status}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </Section>

            <Section title="Pagamentos">
              {dossier.payments.length === 0 ? (
                <p className="text-sm text-muted-foreground">Nenhum pagamento</p>
              ) : (
                <ul className="space-y-1 text-sm max-h-40 overflow-y-auto">
                  {dossier.payments.map((p) => (
                    <li key={p.id} className="flex justify-between gap-2">
                      <span>
                        {p.installment_number === 0
                          ? 'Entrada'
                          : `Prestação ${p.installment_number}`}
                      </span>
                      <span className={p.status === 'paid' ? 'text-green-600' : ''}>
                        {formatMoney(p.amount_paid)} / {formatMoney(p.amount_due)}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </Section>

            <Section title="Documentos">
              {dossier.documents.length === 0 ? (
                <p className="text-sm text-muted-foreground">Nenhum documento</p>
              ) : (
                <ul className="space-y-1 text-sm">
                  {dossier.documents.map((d) => (
                    <li key={d.id}>
                      {d.title}{' '}
                      <span className="text-muted-foreground">({d.document_type})</span>
                    </li>
                  ))}
                </ul>
              )}
            </Section>

            <Section title="Timeline">
              {dossier.timeline.length === 0 ? (
                <p className="text-sm text-muted-foreground">Sem eventos</p>
              ) : (
                <ol className="space-y-2 text-xs max-h-48 overflow-y-auto">
                  {dossier.timeline.map((t) => (
                    <li key={t.id} className="border-l-2 border-muted pl-3">
                      <p className="font-medium">{t.action}</p>
                      <p className="text-muted-foreground">
                        {new Date(t.created_at).toLocaleString('pt-PT')}
                        {t.user_name ? ` · ${t.user_name}` : ''}
                      </p>
                    </li>
                  ))}
                </ol>
              )}
            </Section>

            <Section title="Observações">
              <p className="text-sm text-muted-foreground whitespace-pre-wrap">
                {dossier.notes || '—'}
              </p>
            </Section>
          </>
        )}
      </div>
    </div>
  )
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
        {title}
      </p>
      <Separator className="mb-2" />
      {children}
    </div>
  )
}
