import { useRef, useState } from 'react'
import { CheckCircle2, FileJson, Info, Upload } from 'lucide-react'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { notify } from '@/lib/notify'
import { useGeoJsonImport } from '@/modules/gis/hooks/useDevelopmentMap'

interface MapGeoJsonImportDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  developmentId: string
  developmentName?: string
  lotsTotal?: number
  lotsWithGeometry?: number
  required?: boolean
}

type WizardStep = 'intro' | 'upload' | 'done'

export function MapGeoJsonImportDialog({
  open,
  onOpenChange,
  developmentId,
  developmentName,
  lotsTotal = 0,
  lotsWithGeometry = 0,
  required = false,
}: MapGeoJsonImportDialogProps) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [fileName, setFileName] = useState<string | null>(null)
  const [step, setStep] = useState<WizardStep>('intro')
  const [lastReport, setLastReport] = useState<{
    updated: number
    not_found: string[]
    total_features: number
  } | null>(null)
  const importMutation = useGeoJsonImport(developmentId)

  const missing = Math.max(0, lotsTotal - lotsWithGeometry)

  const resetWizard = () => {
    setStep('intro')
    setFileName(null)
    setLastReport(null)
    if (inputRef.current) inputRef.current.value = ''
  }

  const handleClose = (next: boolean) => {
    if (!next) {
      if (required && missing > 0) {
        notify.error('Importe o parcelamento GeoJSON para activar o mapa deste empreendimento.')
        return
      }
      resetWizard()
    }
    onOpenChange(next)
  }

  const handleImport = async () => {
    const file = inputRef.current?.files?.[0]
    if (!file) {
      notify.error('Seleccione um ficheiro GeoJSON')
      return
    }

    try {
      const text = await file.text()
      const payload = JSON.parse(text) as { type: string; features: unknown[] }
      if (payload.type !== 'FeatureCollection' || !Array.isArray(payload.features)) {
        notify.error('GeoJSON inválido — esperado FeatureCollection')
        return
      }

      const report = (await importMutation.mutateAsync(payload)) as {
        updated: number
        not_found?: string[]
        total_features: number
      }
      setLastReport({
        updated: report.updated,
        not_found: report.not_found ?? [],
        total_features: report.total_features,
      })
      setStep('done')
      notify.success(`${report.updated} lote(s) associados ao mapa`)
      if (report.not_found?.length) {
        notify.error(`${report.not_found.length} feature(s) sem lote correspondente no ERP`)
      }
    } catch {
      notify.error('Não foi possível importar o GeoJSON')
    }
  }

  const finish = () => {
    resetWizard()
    onOpenChange(false)
  }

  return (
    <Dialog open={open} onOpenChange={handleClose}>
      <DialogContent className="max-w-lg">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <FileJson className="h-5 w-5" />
            Assistente de importação GeoJSON
          </DialogTitle>
          <DialogDescription>
            {developmentName ?? 'Empreendimento'} — associa polígonos aos lotes existentes em
            PostgreSQL (módulo Lotes).
          </DialogDescription>
        </DialogHeader>

        {step === 'intro' && (
          <div className="space-y-4 text-sm">
            {lotsTotal > 0 && (
              <div className="rounded-lg border bg-muted/40 p-3">
                <p className="font-medium">Estado actual</p>
                <p className="text-muted-foreground">
                  {lotsWithGeometry}/{lotsTotal} lotes com polígono
                  {missing > 0 && ` · ${missing} pendente(s)`}
                </p>
              </div>
            )}
            <div className="flex gap-3">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
              <div className="space-y-2 text-muted-foreground">
                <p>
                  Cada feature do GeoJSON deve corresponder a um lote já cadastrado no ERP, usando
                  uma destas propriedades:
                </p>
                <ul className="list-inside list-disc space-y-1">
                  <li>
                    <code className="text-xs">lot_id</code> — UUID do lote
                  </li>
                  <li>
                    <code className="text-xs">code</code> — número de registo (
                    <code className="text-xs">registry_number</code>)
                  </li>
                  <li>
                    <code className="text-xs">lot_number</code> +{' '}
                    <code className="text-xs">block</code>
                  </li>
                </ul>
                <p>
                  Coordenadas UTM (ex. EPSG:32737) ou WGS84 são convertidas automaticamente para o
                  Google Maps.
                </p>
              </div>
            </div>
          </div>
        )}

        {step === 'upload' && (
          <div className="space-y-3">
            <label className="flex cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border border-dashed p-8 transition-colors hover:bg-muted/40">
              <Upload className="h-8 w-8 text-muted-foreground" />
              <span className="text-sm font-medium">Seleccionar ficheiro GeoJSON</span>
              <span className="text-xs text-muted-foreground">.geojson, .json</span>
              <input
                ref={inputRef}
                type="file"
                accept=".geojson,.json,application/geo+json,application/json"
                className="sr-only"
                onChange={(event) => setFileName(event.target.files?.[0]?.name ?? null)}
              />
            </label>
            {fileName && <p className="text-sm text-muted-foreground">Ficheiro: {fileName}</p>}
          </div>
        )}

        {step === 'done' && lastReport && (
          <div className="space-y-3 text-sm">
            <div className="flex items-center gap-2 text-green-700 dark:text-green-400">
              <CheckCircle2 className="h-5 w-5" />
              <span className="font-medium">Importação concluída</span>
            </div>
            <ul className="space-y-1 text-muted-foreground">
              <li>{lastReport.updated} lote(s) actualizados em PostgreSQL</li>
              <li>{lastReport.total_features} feature(s) no ficheiro</li>
              {lastReport.not_found.length > 0 && (
                <li className="text-destructive">
                  {lastReport.not_found.length} sem correspondência no ERP
                </li>
              )}
            </ul>
            <p className="text-muted-foreground">
              O mapa Google Maps actualiza automaticamente em poucos segundos.
            </p>
          </div>
        )}

        <DialogFooter className="gap-2 sm:gap-0">
          {step === 'intro' && (
            <>
              {!required && (
                <Button variant="outline" onClick={() => handleClose(false)}>
                  Mais tarde
                </Button>
              )}
              <Button onClick={() => setStep('upload')}>Continuar</Button>
            </>
          )}
          {step === 'upload' && (
            <>
              <Button variant="outline" onClick={() => setStep('intro')}>
                Voltar
              </Button>
              <Button loading={importMutation.isPending} onClick={() => void handleImport()}>
                Importar para PostgreSQL
              </Button>
            </>
          )}
          {step === 'done' && <Button onClick={finish}>Fechar e ver mapa</Button>}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
