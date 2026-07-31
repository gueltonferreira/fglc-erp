import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { AlertTriangle, Upload } from 'lucide-react'
import { Link } from 'react-router-dom'
import { DataTable, type DataTableColumn } from '@/components/common/DataTable'
import { PageHeader } from '@/components/common/PageHeader'
import { Can } from '@/components/auth/Can'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from '@/components/ui/form'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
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
import { SearchInput } from '@/components/crud/SearchInput'
import { notify } from '@/lib/notify'
import { notifyAxiosError } from '@/lib/api-error'
import { formatDate } from '@/lib/locale'
import { formatMoney } from '@/lib/sale-utils'
import { developmentService } from '@/services/resources'
import { settlementService, type Settlement } from '@/services/settlements'
import { getAccessToken } from '@/services/api'
import { PERMISSIONS } from '@/types/auth'

const paymentSchema = z.object({
  payment_date: z.string().min(1, 'Obrigatório'),
  amount: z.coerce.number().positive('Valor deve ser positivo'),
  payment_method: z.string().min(1, 'Obrigatório'),
  bank: z.string().optional(),
  reference: z.string().optional(),
  notes: z.string().optional(),
})

type PaymentFormValues = z.infer<typeof paymentSchema>

const STATUS_VARIANT: Record<string, 'default' | 'secondary' | 'destructive' | 'outline'> = {
  paid: 'default',
  partial: 'secondary',
  pending: 'outline',
  overdue: 'destructive',
}

export function SettlementsPage() {
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [developmentFilter, setDevelopmentFilter] = useState<string>('')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [payOpen, setPayOpen] = useState(false)

  const { data: reconciliation } = useQuery({
    queryKey: ['settlements', 'reconciliation'],
    queryFn: () => settlementService.getReconciliation(),
  })

  const { data: alerts } = useQuery({
    queryKey: ['settlements', 'alerts'],
    queryFn: () => settlementService.getAlerts(10),
  })

  const { data, isLoading } = useQuery({
    queryKey: ['settlements', search, developmentFilter],
    queryFn: () =>
      settlementService.list({
        limit: 100,
        search: search || undefined,
        development_id: developmentFilter || undefined,
      }),
  })

  const { data: developments } = useQuery({
    queryKey: ['developments', 'settlements'],
    queryFn: () => developmentService.list({ limit: 100 }),
  })

  const { data: selected, isLoading: detailLoading } = useQuery({
    queryKey: ['settlements', selectedId],
    queryFn: () => settlementService.get(selectedId!),
    enabled: !!selectedId,
  })

  const { data: payments, isLoading: paymentsLoading } = useQuery({
    queryKey: ['settlements', selectedId, 'payments'],
    queryFn: () => settlementService.listPayments(selectedId!),
    enabled: !!selectedId,
  })

  const payForm = useForm<PaymentFormValues>({
    resolver: zodResolver(paymentSchema),
    defaultValues: {
      payment_date: new Date().toISOString().slice(0, 10),
      amount: 0,
      payment_method: 'transferencia',
      bank: '',
      reference: '',
      notes: '',
    },
  })

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['settlements'] })
    void queryClient.invalidateQueries({ queryKey: ['settlements-dashboard'] })
  }

  const payMutation = useMutation({
    mutationFn: (values: PaymentFormValues) =>
      settlementService.registerPayment(selectedId!, values),
    onSuccess: () => {
      invalidate()
      setPayOpen(false)
      payForm.reset()
      notify.success('Pagamento registado')
    },
    onError: (err) => notifyAxiosError(notify, err, 'Não foi possível registar o pagamento'),
  })

  const columns = useMemo<DataTableColumn<Settlement>[]>(
    () => [
      {
        key: 'lot',
        header: 'Lote',
        cell: (r) => (
          <div>
            <p className="font-medium">{r.lot_code}</p>
            <p className="text-xs text-muted-foreground">{r.development_name}</p>
          </div>
        ),
      },
      {
        key: 'client',
        header: 'Cliente',
        cell: (r) => r.client_name ?? '—',
      },
      {
        key: 'contract',
        header: 'Contrato',
        cell: (r) => r.contract_number ?? '—',
      },
      {
        key: 'sale',
        header: 'Valor venda',
        cell: (r) => formatMoney(r.sale_value),
      },
      {
        key: 'due',
        header: 'Devido',
        cell: (r) => formatMoney(r.amount_due),
      },
      {
        key: 'paid',
        header: 'Pago',
        cell: (r) => formatMoney(r.amount_paid),
      },
      {
        key: 'balance',
        header: 'Saldo',
        cell: (r) => formatMoney(r.remaining_balance),
      },
      {
        key: 'status',
        header: 'Estado',
        cell: (r) => (
          <Badge variant={STATUS_VARIANT[r.status] ?? 'secondary'}>{r.status_label}</Badge>
        ),
      },
    ],
    [],
  )

  const downloadAttachment = async (attachmentId: string, fileName: string) => {
    const token = getAccessToken()
    const response = await fetch(settlementService.attachmentDownloadUrl(attachmentId), {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (!response.ok) {
      notify.error('Não foi possível descarregar o anexo')
      return
    }
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = fileName
    anchor.click()
    URL.revokeObjectURL(url)
  }

  const openPay = () => {
    if (!selected) return
    payForm.reset({
      payment_date: new Date().toISOString().slice(0, 10),
      amount: Number(selected.remaining_balance),
      payment_method: 'transferencia',
      bank: '',
      reference: '',
      notes: '',
    })
    setPayOpen(true)
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Liquidações ao Empreendimento"
        description="Obrigações traceáveis por lote vendido — pagamentos parciais com histórico completo."
      />

      {reconciliation && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <ReconCard
            title="Recebido de clientes"
            value={formatMoney(reconciliation.total_received_from_customers)}
          />
          <ReconCard
            title="Devido a proprietários"
            value={formatMoney(reconciliation.total_owed_to_development_owners)}
          />
          <ReconCard
            title="Já pago"
            value={formatMoney(reconciliation.total_already_paid)}
          />
          <ReconCard
            title="Saldo em dívida"
            value={formatMoney(reconciliation.outstanding_balance)}
            alert={Number(reconciliation.outstanding_balance) > 0}
          />
        </div>
      )}

      {alerts && alerts.length > 0 && (
        <Card className="border-destructive/30">
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-base text-destructive">
              <AlertTriangle className="h-4 w-4" />
              Alertas — liquidações pendentes ou em atraso
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {alerts.map((alert) => (
              <div
                key={alert.settlement_id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border p-3 text-sm"
              >
                <div>
                  <p className="font-medium">
                    {alert.lot_code} — {alert.client_name ?? 'Cliente'}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {alert.development_name} · {alert.contract_number ?? 'Sem contrato'}
                    {alert.days_overdue != null && ` · ${alert.days_overdue} dias em atraso`}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <span className="font-semibold">{formatMoney(alert.remaining_balance)}</span>
                  <Button size="sm" variant="outline" asChild>
                    <Link to={`/sales/${alert.workflow_instance_id}`}>Ver negócio</Link>
                  </Button>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <div className="flex flex-wrap gap-3">
        <SearchInput
          value={search}
          onChange={setSearch}
          placeholder="Pesquisar lote, cliente, contrato…"
        />
        <Select value={developmentFilter || 'all'} onValueChange={(v) => setDevelopmentFilter(v === 'all' ? '' : v)}>
          <SelectTrigger className="w-[220px]">
            <SelectValue placeholder="Todos os empreendimentos" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todos</SelectItem>
            {developments?.items.map((d) => (
              <SelectItem key={d.id} value={d.id}>
                {d.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-5">
        <div className="xl:col-span-3">
          <DataTable
            columns={columns}
            data={data?.items ?? []}
            loading={isLoading}
            onRowClick={(row) => setSelectedId(row.id)}
          />
        </div>

        <div className="xl:col-span-2">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Detalhe da liquidação</CardTitle>
              <CardDescription>Histórico de pagamentos e anexos</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {!selectedId ? (
                <p className="text-sm text-muted-foreground">
                  Seleccione uma obrigação para ver detalhes e registar pagamentos.
                </p>
              ) : detailLoading || !selected ? (
                <p className="text-sm text-muted-foreground">A carregar…</p>
              ) : (
                <>
                  <div className="space-y-2 text-sm">
                    <Row label="Lote" value={selected.lot_code} />
                    <Row label="Cliente" value={selected.client_name ?? '—'} />
                    <Row label="Contrato" value={selected.contract_number ?? '—'} />
                    <Row label="Negócio" value={selected.workflow_reference ?? '—'} />
                    <Row label="Comercial" value={selected.commercial_agent_name ?? '—'} />
                    <Row label="Valor venda" value={formatMoney(selected.sale_value)} />
                    <Row label="Devido" value={formatMoney(selected.amount_due)} />
                    <Row label="Pago" value={formatMoney(selected.amount_paid)} />
                    <Row label="Saldo" value={formatMoney(selected.remaining_balance)} />
                    <Row
                      label="Estado"
                      value={
                        <Badge variant={STATUS_VARIANT[selected.status] ?? 'secondary'}>
                          {selected.status_label}
                        </Badge>
                      }
                    />
                  </div>

                  <Can permission={PERMISSIONS.SETTLEMENTS_PAYMENTS}>
                    {Number(selected.remaining_balance) > 0 && (
                      <Button size="sm" onClick={openPay}>
                        Registar pagamento
                      </Button>
                    )}
                  </Can>

                  <div>
                    <p className="mb-2 text-sm font-medium">Histórico de pagamentos</p>
                    {paymentsLoading ? (
                      <p className="text-sm text-muted-foreground">A carregar…</p>
                    ) : !payments?.length ? (
                      <p className="text-sm text-muted-foreground">Sem pagamentos registados.</p>
                    ) : (
                      <Table>
                        <TableHeader>
                          <TableRow>
                            <TableHead>Data</TableHead>
                            <TableHead>Valor</TableHead>
                            <TableHead>Anexos</TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {payments.map((payment) => (
                            <TableRow key={payment.id}>
                              <TableCell>{formatDate(payment.payment_date)}</TableCell>
                              <TableCell>{formatMoney(payment.amount)}</TableCell>
                              <TableCell>
                                <div className="flex flex-wrap gap-1">
                                  {payment.attachments.map((att) => (
                                    <Button
                                      key={att.id}
                                      size="sm"
                                      variant="ghost"
                                      className="h-7 px-2 text-xs"
                                      onClick={() =>
                                        void downloadAttachment(att.id, att.file_name)
                                      }
                                    >
                                      {att.file_name}
                                    </Button>
                                  ))}
                                  <Can permission={PERMISSIONS.SETTLEMENTS_ATTACHMENTS}>
                                    <label className="cursor-pointer">
                                      <input
                                        type="file"
                                        className="hidden"
                                        accept=".pdf,.png,.jpg,.jpeg"
                                        onChange={async (e) => {
                                          const file = e.target.files?.[0]
                                          if (!file) return
                                          try {
                                            await settlementService.uploadAttachment(
                                              payment.id,
                                              file,
                                            )
                                            invalidate()
                                            notify.success('Anexo carregado')
                                          } catch {
                                            notify.error('Falha ao carregar anexo')
                                          }
                                          e.target.value = ''
                                        }}
                                      />
                                      <Button size="sm" variant="outline" className="h-7" asChild>
                                        <span>
                                          <Upload className="mr-1 h-3 w-3" />
                                          Anexo
                                        </span>
                                      </Button>
                                    </label>
                                  </Can>
                                </div>
                              </TableCell>
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>
                    )}
                  </div>
                </>
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      <Dialog open={payOpen} onOpenChange={setPayOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Registar pagamento de liquidação</DialogTitle>
          </DialogHeader>
          <Form {...payForm}>
            <form
              className="space-y-4"
              onSubmit={payForm.handleSubmit((v) => payMutation.mutate(v))}
            >
              <FormField
                control={payForm.control}
                name="payment_date"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Data</FormLabel>
                    <FormControl>
                      <Input type="date" {...field} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={payForm.control}
                name="amount"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Valor (Mt)</FormLabel>
                    <FormControl>
                      <Input type="number" step="0.01" {...field} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={payForm.control}
                name="payment_method"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Método</FormLabel>
                    <Select onValueChange={field.onChange} value={field.value}>
                      <FormControl>
                        <SelectTrigger>
                          <SelectValue />
                        </SelectTrigger>
                      </FormControl>
                      <SelectContent>
                        <SelectItem value="transferencia">Transferência</SelectItem>
                        <SelectItem value="numerario">Numerário</SelectItem>
                        <SelectItem value="cheque">Cheque</SelectItem>
                        <SelectItem value="multibanco">Multibanco</SelectItem>
                        <SelectItem value="outro">Outro</SelectItem>
                      </SelectContent>
                    </Select>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={payForm.control}
                name="reference"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Referência</FormLabel>
                    <FormControl>
                      <Input {...field} />
                    </FormControl>
                  </FormItem>
                )}
              />
              <FormField
                control={payForm.control}
                name="notes"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Notas</FormLabel>
                    <FormControl>
                      <Textarea {...field} />
                    </FormControl>
                  </FormItem>
                )}
              />
              <DialogFooter>
                <Button type="button" variant="outline" onClick={() => setPayOpen(false)}>
                  Cancelar
                </Button>
                <Button type="submit" loading={payMutation.isPending}>
                  Registar
                </Button>
              </DialogFooter>
            </form>
          </Form>
        </DialogContent>
      </Dialog>
    </div>
  )
}

function ReconCard({
  title,
  value,
  alert,
}: {
  title: string
  value: string
  alert?: boolean
}) {
  return (
    <Card className={alert ? 'border-destructive/40' : undefined}>
      <CardHeader className="pb-2">
        <CardDescription>{title}</CardDescription>
        <CardTitle className={`text-2xl ${alert ? 'text-destructive' : ''}`}>{value}</CardTitle>
      </CardHeader>
    </Card>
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
