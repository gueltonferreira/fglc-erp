import { Link, useLocation, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, Map, Upload } from 'lucide-react'
import { LotInfoCard } from '@/components/lots/LotInfoCard'
import { PageHeader } from '@/components/common/PageHeader'
import { InlineLoader } from '@/components/feedback/LoadingScreen'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { formatDate } from '@/lib/locale'
import { formatMoney } from '@/lib/sale-utils'
import { lotHasGeometry } from '@/lib/lot-geometry'
import { lotService } from '@/services/resources'
import { LOT_TYPE_LABELS } from '@/types/lot'
import { PERMISSIONS } from '@/types/auth'
import { Can } from '@/components/auth/Can'

export function LotDetailPage() {
  const { id } = useParams<{ id: string }>()
  const location = useLocation()

  const { data, isLoading, isError } = useQuery({
    queryKey: ['lots', id],
    queryFn: () => lotService.get(id!),
    enabled: !!id,
  })

  if (!id) {
    return (
      <div className="space-y-4">
        <Button variant="ghost" asChild>
          <Link to="/lots">
            <ArrowLeft className="mr-2 h-4 w-4" />
            Voltar
          </Link>
        </Button>
        <p className="text-sm text-destructive">Identificador do lote inválido.</p>
      </div>
    )
  }

  if (isLoading) {
    return <InlineLoader message="A carregar lote…" />
  }

  if (isError || !data) {
    return (
      <div className="space-y-4">
        <Button variant="ghost" asChild>
          <Link to="/lots">
            <ArrowLeft className="mr-2 h-4 w-4" />
            Lotes
          </Link>
        </Button>
        <p className="text-sm text-destructive">Lote não encontrado.</p>
      </div>
    )
  }

  const code = data.development_code
    ? `${data.development_code}-${data.lot_number}`
    : data.lot_number

  const backHref =
    (location.state as { fromMap?: string } | null)?.fromMap ??
    (data.development_id
      ? `/map?development=${data.development_id}&lot=${data.id}&preview=1`
      : '/lots')
  const backLabel = backHref.startsWith('/map') ? 'Mapa operacional' : 'Lotes'

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2">
        <Button variant="ghost" size="sm" asChild>
          <Link to={backHref}>
            <ArrowLeft className="mr-2 h-4 w-4" />
            {backLabel}
          </Link>
        </Button>
      </div>

      <PageHeader
        title={code}
        description={
          data.development_name
            ? `${data.development_name}${data.block ? ` · Quadra ${data.block}` : ''}`
            : 'Detalhe do lote'
        }
        actions={
          <div className="flex flex-wrap gap-2">
            <Can permission={PERMISSIONS.MAP_VIEW}>
              <Button variant="outline" asChild>
                <Link to={`/map?development=${data.development_id}&lot=${data.id}&preview=1`}>
                  <Map className="mr-2 h-4 w-4" />
                  Ver no mapa
                </Link>
              </Button>
            </Can>
            {data.status === 'available' && (
              <Can permission={PERMISSIONS.WORKFLOW_SALES_CREATE}>
                <Button asChild>
                  <Link to={`/sales/start?lot=${data.id}`}>Reservar lote</Link>
                </Button>
              </Can>
            )}
            <Can permission={PERMISSIONS.LOTS_UPDATE}>
              {!lotHasGeometry(data) && (
                <Button variant="outline" asChild>
                  <Link to={`/map?development=${data.development_id}&import=1`}>
                    <Upload className="mr-2 h-4 w-4" />
                    Importar polígono
                  </Link>
                </Button>
              )}
            </Can>
          </div>
        }
      />

      <div className="grid gap-4 md:grid-cols-2">
        <LotInfoCard lot={data} title="Identificação do lote" />

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">Valores</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <Row label="Preço" value={formatMoney(data.price)} />
            <Row label="Tipo" value={LOT_TYPE_LABELS[data.lot_type] ?? data.lot_type} />
            <Row label="Registo" value={data.registry_number ?? '—'} />
            <Row label="Quadra" value={data.block ?? '—'} />
            <Row
              label="Geometria GIS"
              value={lotHasGeometry(data) ? 'Polígono em PostgreSQL' : 'Pendente — importar GeoJSON'}
            />
          </CardContent>
        </Card>

        <Card className="md:col-span-2">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">Observações e metadados</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <Row label="Notas" value={data.notes?.trim() ? data.notes : '—'} />
            <Row label="Criado em" value={formatDate(data.created_at)} />
            <Row label="Actualizado em" value={formatDate(data.updated_at)} />
          </CardContent>
        </Card>
      </div>
    </div>
  )
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex justify-between gap-4">
      <span className="text-muted-foreground">{label}</span>
      <span className="text-right font-medium">{value}</span>
    </div>
  )
}
