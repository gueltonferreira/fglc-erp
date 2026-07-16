import { MapPin, Upload } from 'lucide-react'
import { Button } from '@/components/ui/button'

interface MapGeometryEmptyStateProps {
  lotsTotal: number
  lotsWithGeometry: number
  canImport: boolean
  onImport: () => void
}

export function MapGeometryEmptyState({
  lotsTotal,
  lotsWithGeometry,
  canImport,
  onImport,
}: MapGeometryEmptyStateProps) {
  const missing = Math.max(0, lotsTotal - lotsWithGeometry)
  const noPolygons = lotsWithGeometry === 0

  if (lotsTotal === 0) {
    return (
      <div className="pointer-events-none absolute inset-0 z-10 flex items-center justify-center bg-background/60 p-6 backdrop-blur-[1px]">
        <div className="pointer-events-auto max-w-md rounded-lg border bg-background p-6 text-center shadow-lg">
          <MapPin className="mx-auto mb-3 h-10 w-10 text-muted-foreground" />
          <p className="font-semibold">Sem lotes neste empreendimento</p>
          <p className="mt-2 text-sm text-muted-foreground">
            Cadastre lotes no módulo <strong>Lotes</strong> antes de importar o parcelamento
            vectorial.
          </p>
        </div>
      </div>
    )
  }

  if (!noPolygons && missing === 0) return null

  return (
    <div className="pointer-events-none absolute inset-0 z-10 flex items-center justify-center bg-background/50 p-6">
      <div className="pointer-events-auto max-w-md rounded-lg border bg-background p-6 text-center shadow-lg">
        <MapPin className="mx-auto mb-3 h-10 w-10 text-primary" />
        <p className="font-semibold">
          {noPolygons ? 'Nenhum polígono no mapa' : 'Cobertura GIS incompleta'}
        </p>
        <p className="mt-2 text-sm text-muted-foreground">
          {noPolygons
            ? `Existem ${lotsTotal} lote(s) no ERP sem geometria em PostgreSQL. Importe o parcelamento GeoJSON para visualizar os lotes no Google Maps.`
            : `${missing} de ${lotsTotal} lote(s) ainda sem polígono. Importe ou actualize o GeoJSON.`}
        </p>
        {canImport && (
          <Button className="mt-4" onClick={onImport}>
            <Upload className="mr-2 h-4 w-4" />
            Abrir assistente GeoJSON
          </Button>
        )}
      </div>
    </div>
  )
}
