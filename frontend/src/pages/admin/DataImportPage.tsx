import { useCallback, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import {
  AlertCircle,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Loader2,
  Upload,
} from 'lucide-react'
import { PageHeader } from '@/components/common/PageHeader'
import { Can } from '@/components/auth/Can'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { notify } from '@/lib/notify'
import { formatLotArea, formatLotDimensionLine } from '@/lib/lot-utils'
import { dataImportService } from '@/services/data-import'
import { developmentService } from '@/services/resources'
import type {
  ColumnMapping,
  ImportLotsResponse,
  ImportRowPreview,
  ValidateLotsResponse,
} from '@/types/data-import'
import { PERMISSIONS } from '@/types/auth'

const STEPS = [
  'Empreendimento',
  'Ficheiro Excel',
  'Mapeamento',
  'Validação',
  'Pré-visualização',
  'Importar',
  'Relatório',
]

const EMPTY_MAPPING: ColumnMapping = {
  code: null,
  block: null,
  lot_number: null,
  lot_type: null,
  width: null,
  length: null,
  area: null,
  price: null,
  status: null,
  notes: null,
}

export function DataImportPage() {
  const [step, setStep] = useState(1)
  const [developmentId, setDevelopmentId] = useState<string>('')
  const [fileName, setFileName] = useState<string>('')
  const [headers, setHeaders] = useState<string[]>([])
  const [rows, setRows] = useState<Record<string, unknown>[]>([])
  const [mapping, setMapping] = useState<ColumnMapping>(EMPTY_MAPPING)
  const [validation, setValidation] = useState<ValidateLotsResponse | null>(null)
  const [report, setReport] = useState<ImportLotsResponse | null>(null)

  const { data: developments } = useQuery({
    queryKey: ['developments', 'import'],
    queryFn: () => developmentService.list({ limit: 200 }),
  })

  const { data: fields } = useQuery({
    queryKey: ['data-import', 'fields'],
    queryFn: () => dataImportService.getFields(),
  })

  const parseMutation = useMutation({
    mutationFn: (file: File) => dataImportService.parseFile(file),
    onSuccess: (data) => {
      setHeaders(data.headers)
      setRows(data.rows)
      setMapping(data.suggested_mapping)
      notify.success(`${data.total_rows} linhas lidas do ficheiro`)
      setStep(3)
    },
    onError: () => notify.error('Não foi possível ler o ficheiro Excel'),
  })

  const validateMutation = useMutation({
    mutationFn: () =>
      dataImportService.validate({
        development_id: developmentId,
        column_mapping: mapping,
        rows,
      }),
    onSuccess: (data) => {
      setValidation(data)
      if (data.valid) {
        notify.success('Validação concluída sem erros')
        setStep(5)
      } else {
        notify.error(`${data.error_count} erro(s) encontrado(s)`)
      }
    },
    onError: () => notify.error('Falha na validação'),
  })

  const importMutation = useMutation({
    mutationFn: () =>
      dataImportService.import({
        development_id: developmentId,
        column_mapping: mapping,
        rows,
      }),
    onSuccess: (data) => {
      setReport(data)
      notify.success(`${data.report.imported} lotes importados`)
      setStep(7)
    },
    onError: (err: { response?: { data?: { detail?: string } } }) => {
      notify.error(err.response?.data?.detail ?? 'Falha na importação')
    },
  })

  const handleFileChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0]
      if (!file) return
      setFileName(file.name)
      parseMutation.mutate(file)
    },
    [parseMutation]
  )

  const devName =
    developments?.items.find((d) => d.id === developmentId)?.name ?? '—'

  const canNextFromStep1 = !!developmentId
  const canNextFromStep2 = rows.length > 0
  const canImport = validation?.valid === true

  return (
    <div className="space-y-6">
      <PageHeader
        title="Importação de Dados"
        description="Assistente para importar lotes reais a partir de ficheiro Excel (.xlsx)."
        actions={
          <Button variant="outline" size="sm" onClick={() => void dataImportService.downloadTemplate()}>
            <Download className="mr-2 h-4 w-4" />
            Modelo Excel
          </Button>
        }
      />

      <div className="flex flex-wrap gap-2">
        {STEPS.map((label, index) => {
          const num = index + 1
          const active = step === num
          const done = step > num
          return (
            <Badge
              key={label}
              variant={active ? 'default' : done ? 'secondary' : 'outline'}
              className="px-3 py-1"
            >
              {num}. {label}
            </Badge>
          )
        })}
      </div>

      {step === 1 && (
        <Card>
          <CardHeader>
            <CardTitle>Passo 1 — Selecionar Empreendimento</CardTitle>
            <CardDescription>
              Escolha o empreendimento de destino (ex.: Vila Cumbula).
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <Select value={developmentId} onValueChange={setDevelopmentId}>
              <SelectTrigger className="max-w-md">
                <SelectValue placeholder="Seleccionar empreendimento…" />
              </SelectTrigger>
              <SelectContent>
                {developments?.items.map((dev) => (
                  <SelectItem key={dev.id} value={dev.id}>
                    {dev.name} ({dev.code})
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {developmentId && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => void dataImportService.exportLots(developmentId)}
              >
                <Download className="mr-2 h-4 w-4" />
                Exportar lotes actuais
              </Button>
            )}
            <div className="flex justify-end">
              <Button disabled={!canNextFromStep1} onClick={() => setStep(2)}>
                Seguinte
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {step === 2 && (
        <Card>
          <CardHeader>
            <CardTitle>Passo 2 — Selecionar ficheiro Excel</CardTitle>
            <CardDescription>
              Empreendimento: <strong>{devName}</strong> — apenas ficheiros .xlsx
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <label className="flex cursor-pointer flex-col items-center gap-3 rounded-lg border-2 border-dashed p-10 hover:bg-muted/50">
              <FileSpreadsheet className="h-10 w-10 text-muted-foreground" />
              <span className="text-sm text-muted-foreground">
                {fileName || 'Clique para seleccionar .xlsx'}
              </span>
              <input
                type="file"
                accept=".xlsx"
                className="hidden"
                onChange={handleFileChange}
                disabled={parseMutation.isPending}
              />
              {parseMutation.isPending && (
                <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
              )}
            </label>
            <div className="flex justify-between">
              <Button variant="outline" onClick={() => setStep(1)}>
                Anterior
              </Button>
              <Button disabled={!canNextFromStep2} onClick={() => setStep(3)}>
                Seguinte
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {step === 3 && (
        <Card>
          <CardHeader>
            <CardTitle>Passo 3 — Mapear colunas</CardTitle>
            <CardDescription>
              Mapeamento automático detectado. Ajuste se necessário ({rows.length} linhas).
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              {fields?.map((field) => (
                <div key={field.key} className="flex items-center gap-3">
                  <span className="w-32 text-sm font-medium">{field.label}</span>
                  <Select
                    value={mapping[field.key as keyof ColumnMapping] ?? '__none__'}
                    onValueChange={(value) =>
                      setMapping((prev) => ({
                        ...prev,
                        [field.key]: value === '__none__' ? null : value,
                      }))
                    }
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="—" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="__none__">— não mapear —</SelectItem>
                      {headers.map((h) => (
                        <SelectItem key={h} value={h}>
                          {h}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              ))}
            </div>
            <div className="flex justify-between">
              <Button variant="outline" onClick={() => setStep(2)}>
                Anterior
              </Button>
              <Button onClick={() => setStep(4)}>Seguinte</Button>
            </div>
          </CardContent>
        </Card>
      )}

      {step === 4 && (
        <Card>
          <CardHeader>
            <CardTitle>Passo 4 — Validar dados</CardTitle>
            <CardDescription>
              Verificação de códigos únicos, áreas/preços positivos e duplicados.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <Button
              onClick={() => validateMutation.mutate()}
              disabled={validateMutation.isPending}
            >
              {validateMutation.isPending ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              ) : (
                <CheckCircle2 className="mr-2 h-4 w-4" />
              )}
              Executar validação
            </Button>

            {validation && !validation.valid && (
              <div className="rounded-lg border border-destructive/50 bg-destructive/5 p-4">
                <div className="mb-2 flex items-center gap-2 text-destructive">
                  <AlertCircle className="h-4 w-4" />
                  <span className="font-medium">{validation.error_count} erro(s)</span>
                </div>
                <ul className="max-h-60 space-y-1 overflow-y-auto text-sm">
                  {validation.errors.slice(0, 50).map((err, i) => (
                    <li key={i}>
                      Linha {err.row_number}: {err.message}
                      {err.code ? ` (${err.code})` : ''}
                    </li>
                  ))}
                  {validation.errors.length > 50 && (
                    <li className="text-muted-foreground">
                      … e mais {validation.errors.length - 50} erros
                    </li>
                  )}
                </ul>
              </div>
            )}

            {validation?.valid && (
              <div className="flex items-center gap-2 text-green-600">
                <CheckCircle2 className="h-4 w-4" />
                {validation.valid_rows} linhas válidas de {validation.total_rows}
              </div>
            )}

            <div className="flex justify-between">
              <Button variant="outline" onClick={() => setStep(3)}>
                Anterior
              </Button>
              <Button disabled={!validation?.valid} onClick={() => setStep(5)}>
                Seguinte
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {step === 5 && validation && (
        <Card>
          <CardHeader>
            <CardTitle>Passo 5 — Pré-visualização</CardTitle>
            <CardDescription>
              Primeiras {validation.preview.length} linhas (de {validation.total_rows}).
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <PreviewTable rows={validation.preview} />
            <div className="flex justify-between">
              <Button variant="outline" onClick={() => setStep(4)}>
                Anterior
              </Button>
              <Button onClick={() => setStep(6)}>Seguinte</Button>
            </div>
          </CardContent>
        </Card>
      )}

      {step === 6 && (
        <Card>
          <CardHeader>
            <CardTitle>Passo 6 — Importar</CardTitle>
            <CardDescription>
              {validation?.valid_rows} lotes serão importados para <strong>{devName}</strong>.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <Can permission={PERMISSIONS.DATA_IMPORT_EXECUTE}>
              <Button
                size="lg"
                onClick={() => importMutation.mutate()}
                disabled={!canImport || importMutation.isPending}
              >
                {importMutation.isPending ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <Upload className="mr-2 h-4 w-4" />
                )}
                Confirmar importação
              </Button>
            </Can>
            <div className="flex justify-between">
              <Button variant="outline" onClick={() => setStep(5)}>
                Anterior
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {step === 7 && report && (
        <Card>
          <CardHeader>
            <CardTitle>Passo 7 — Relatório</CardTitle>
            <CardDescription>
              Importação concluída para {report.development_name}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-6">
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
              <StatBox label="Importados" value={report.report.imported} variant="success" />
              <StatBox label="Ignorados" value={report.report.ignored} />
              <StatBox label="Duplicados" value={report.report.duplicated} variant="warning" />
              <StatBox label="Erros" value={report.report.errors} variant="error" />
              <StatBox
                label="Tempo (ms)"
                value={report.report.processing_time_ms}
              />
            </div>
            {report.report.duplicated_codes.length > 0 && (
              <div>
                <p className="mb-2 text-sm font-medium">Códigos duplicados (ignorados)</p>
                <p className="text-sm text-muted-foreground">
                  {report.report.duplicated_codes.slice(0, 20).join(', ')}
                  {report.report.duplicated_codes.length > 20 && '…'}
                </p>
              </div>
            )}
            <Button
              onClick={() => {
                setStep(1)
                setDevelopmentId('')
                setFileName('')
                setRows([])
                setHeaders([])
                setMapping(EMPTY_MAPPING)
                setValidation(null)
                setReport(null)
              }}
            >
              Nova importação
            </Button>
          </CardContent>
        </Card>
      )}
    </div>
  )
}

function PreviewTable({ rows }: { rows: ImportRowPreview[] }) {
  return (
    <div className="overflow-x-auto rounded-md border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Linha</TableHead>
            <TableHead>Código</TableHead>
            <TableHead>Quadra</TableHead>
            <TableHead>Nº</TableHead>
            <TableHead>Dimensão</TableHead>
            <TableHead>Área</TableHead>
            <TableHead>Preço</TableHead>
            <TableHead>Estado</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((row) => (
            <TableRow key={row.row_number} className={row.valid ? '' : 'bg-destructive/10'}>
              <TableCell>{row.row_number}</TableCell>
              <TableCell>{row.code}</TableCell>
              <TableCell>{row.block ?? '—'}</TableCell>
              <TableCell>{row.lot_number}</TableCell>
              <TableCell>
                {formatLotDimensionLine({
                  area: row.area ?? '0',
                  width: row.width,
                  length: row.length,
                }) ?? '—'}
              </TableCell>
              <TableCell>{row.area ? formatLotArea(row.area) : '—'}</TableCell>
              <TableCell>{row.price}</TableCell>
              <TableCell>{row.status}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}

function StatBox({
  label,
  value,
  variant = 'default',
}: {
  label: string
  value: number
  variant?: 'default' | 'success' | 'warning' | 'error'
}) {
  const colors = {
    default: '',
    success: 'text-green-600',
    warning: 'text-amber-600',
    error: 'text-destructive',
  }
  return (
    <div className="rounded-lg border p-4 text-center">
      <p className={`text-2xl font-bold ${colors[variant]}`}>{value}</p>
      <p className="text-xs text-muted-foreground">{label}</p>
    </div>
  )
}
