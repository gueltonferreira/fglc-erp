import { useEffect, useState } from 'react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Badge } from '@/components/ui/badge'
import {
  emptyChecklist,
  type AuditChecklist,
  type AuditLotCatalogEntry,
  type AuditReview,
  type AuditStore,
} from '@/lib/cartography-audit'
import { ChevronLeft, ChevronRight, CheckCircle2, Download } from 'lucide-react'

interface CartographyAuditPanelProps {
  lot: AuditLotCatalogEntry | null
  auditStore: AuditStore
  reviewer: string
  labelPreview: string | null
  onConfirm: (review: AuditReview) => void
  onPrev: () => void
  onNext: () => void
  onExport: () => void
}

export function CartographyAuditPanel({
  lot,
  auditStore,
  reviewer,
  labelPreview,
  onConfirm,
  onPrev,
  onNext,
  onExport,
}: CartographyAuditPanelProps) {
  const existing = lot ? auditStore.reviews.find((r) => r.lot === lot.lot) : undefined

  const [checklist, setChecklist] = useState<AuditChecklist>(emptyChecklist())
  const [observations, setObservations] = useState('')
  const [notes, setNotes] = useState('')

  useEffect(() => {
    if (!lot) return
    const review = auditStore.reviews.find((r) => r.lot === lot.lot)
    setChecklist(review?.checklist ?? emptyChecklist())
    setObservations(review?.observations ?? '')
    setNotes(review?.notes ?? '')
  }, [lot, auditStore.reviews])

  if (!lot) {
    return (
      <Card className="w-80 shrink-0">
        <CardHeader>
          <CardTitle className="text-base">Auditoria de lote</CardTitle>
          <CardDescription>Pesquise ou navegue para validar um lote.</CardDescription>
        </CardHeader>
      </Card>
    )
  }

  const toggle = (key: keyof AuditChecklist) => {
    setChecklist((prev) => ({ ...prev, [key]: !prev[key] }))
  }

  const handleConfirm = () => {
    const allChecked = Object.values(checklist).every(Boolean)
    onConfirm({
      lot: lot.lot,
      validated: allChecked,
      reviewer,
      date: new Date().toISOString(),
      notes: notes.trim() || (allChecked ? 'ok' : 'pendente'),
      checklist,
      observations: observations.trim() || undefined,
    })
  }

  return (
    <Card className="flex w-80 shrink-0 flex-col overflow-hidden">
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between gap-2">
          <CardTitle className="text-base">Lote {lot.lot}</CardTitle>
          {existing?.validated && (
            <Badge variant="default" className="gap-1">
              <CheckCircle2 className="h-3 w-3" /> Validado
            </Badge>
          )}
        </div>
        <CardDescription>Auditoria cartográfica — sem ERP</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-1 flex-col gap-4 overflow-y-auto pb-4">
        <dl className="grid grid-cols-2 gap-x-2 gap-y-2 text-sm">
          <dt className="text-muted-foreground">Número</dt>
          <dd className="font-medium">{lot.lot}</dd>
          <dt className="text-muted-foreground">Dimensão</dt>
          <dd>{lot.dimension_label}</dd>
          <dt className="text-muted-foreground">Área</dt>
          <dd>{lot.area_m2.toLocaleString('pt-MZ')} m²</dd>
          <dt className="text-muted-foreground">Bloco</dt>
          <dd>{lot.block}</dd>
          <dt className="text-muted-foreground">Estado</dt>
          <dd>{existing?.validated ? 'validado' : lot.temp_status}</dd>
          <dt className="col-span-2 text-muted-foreground">Centróide UTM</dt>
          <dd className="col-span-2 font-mono text-xs">
            E {lot.centroid_utm[0]} · N {lot.centroid_utm[1]}
          </dd>
          <dt className="text-muted-foreground">Camada</dt>
          <dd>{lot.layer}</dd>
        </dl>

        {labelPreview && (
          <div>
            <Label className="text-xs text-muted-foreground">Numeração na planta</Label>
            <img src={labelPreview} alt={`Lote ${lot.lot}`} className="mt-1 max-h-16 rounded border bg-white p-1" />
          </div>
        )}

        <div className="space-y-2">
          <Label className="text-sm font-medium">Checklist</Label>
          {(
            [
              ['position', 'Posição correta'],
              ['numbering', 'Numeração correta'],
              ['boundaries', 'Limites corretos'],
              ['street', 'Rua correta'],
            ] as const
          ).map(([key, label]) => (
            <label key={key} className="flex cursor-pointer items-center gap-2 text-sm">
              <Checkbox checked={checklist[key]} onCheckedChange={() => toggle(key)} />
              {label}
            </label>
          ))}
        </div>

        <div className="space-y-1">
          <Label htmlFor="observations">Observações</Label>
          <Textarea
            id="observations"
            rows={2}
            value={observations}
            onChange={(e) => setObservations(e.target.value)}
            placeholder="Registar divergências…"
          />
        </div>

        <div className="space-y-1">
          <Label htmlFor="notes">Notas</Label>
          <Input id="notes" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="ok" />
        </div>

        <div className="flex gap-2">
          <Button type="button" size="sm" variant="outline" className="flex-1" onClick={onPrev}>
            <ChevronLeft className="mr-1 h-4 w-4" /> Anterior
          </Button>
          <Button type="button" size="sm" variant="outline" className="flex-1" onClick={onNext}>
            Seguinte <ChevronRight className="ml-1 h-4 w-4" />
          </Button>
        </div>

        <Button type="button" onClick={handleConfirm}>
          Confirmar lote
        </Button>

        <Button type="button" variant="ghost" size="sm" onClick={onExport}>
          <Download className="mr-1 h-4 w-4" /> Exportar auditoria JSON
        </Button>
      </CardContent>
    </Card>
  )
}
