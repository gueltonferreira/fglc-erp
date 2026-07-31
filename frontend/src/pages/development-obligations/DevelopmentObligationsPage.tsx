import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Plus, Upload } from 'lucide-react'
import { DataTable, type DataTableColumn } from '@/components/common/DataTable'
import { PageHeader } from '@/components/common/PageHeader'
import { RowActions } from '@/components/crud/RowActions'
import { Can } from '@/components/auth/Can'
import { useConfirm } from '@/components/providers/ConfirmProvider'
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
import { notify } from '@/lib/notify'
import { notifyAxiosError } from '@/lib/api-error'
import { formatDate } from '@/lib/locale'
import { formatMoney } from '@/lib/sale-utils'
import { formatNumber } from '@/lib/utils'
import { developmentService } from '@/services/resources'
import {
  developmentObligationService,
  type DevelopmentObligation,
} from '@/services/developmentObligations'
import { getAccessToken } from '@/services/api'
import { PERMISSIONS } from '@/types/auth'

const schema = z.object({
  name: z.string().min(2, 'Obrigatório'),
  development_id: z.string().min(1, 'Seleccione o empreendimento'),
  description: z.string().optional(),
  status: z.enum(['active', 'inactive']),
  amount_per_lot: z.coerce.number().positive('Valor deve ser positivo'),
})

type FormValues = z.infer<typeof schema>

const paymentSchema = z.object({
  payment_date: z.string().min(1, 'Obrigatório'),
  amount: z.coerce.number().positive('Valor deve ser positivo'),
  payment_method: z.string().min(1, 'Obrigatório'),
  bank: z.string().optional(),
  reference: z.string().optional(),
  notes: z.string().optional(),
})

type PaymentFormValues = z.infer<typeof paymentSchema>

export function DevelopmentObligationsPage() {
  const confirm = useConfirm()
  const queryClient = useQueryClient()
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editing, setEditing] = useState<DevelopmentObligation | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [payOpen, setPayOpen] = useState(false)

  const { data, isLoading } = useQuery({
    queryKey: ['development-obligations'],
    queryFn: () => developmentObligationService.list({ limit: 100 }),
  })

  const { data: developments } = useQuery({
    queryKey: ['developments', 'obligations'],
    queryFn: () => developmentService.list({ limit: 100 }),
  })

  const { data: selected, isLoading: detailLoading } = useQuery({
    queryKey: ['development-obligations', selectedId],
    queryFn: () => developmentObligationService.get(selectedId!),
    enabled: !!selectedId,
  })

  const { data: payments, isLoading: paymentsLoading } = useQuery({
    queryKey: ['development-obligations', selectedId, 'payments'],
    queryFn: () => developmentObligationService.listPayments(selectedId!),
    enabled: !!selectedId,
  })

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: '',
      development_id: '',
      description: '',
      status: 'active',
      amount_per_lot: 150000,
    },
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
    void queryClient.invalidateQueries({ queryKey: ['development-obligations'] })
    void queryClient.invalidateQueries({ queryKey: ['development-obligations-dashboard'] })
  }

  const saveMutation = useMutation({
    mutationFn: (values: FormValues) => {
      const payload = {
        name: values.name,
        development_id: values.development_id,
        description: values.description || null,
        status: values.status,
        calculation_rule_type: 'fixed_per_sold_lot',
        rule_config: { amount_per_lot: values.amount_per_lot },
      }
      return editing
        ? developmentObligationService.update(editing.id, payload)
        : developmentObligationService.create(payload)
    },
    onSuccess: () => {
      notify.success(editing ? 'Obrigação actualizada' : 'Obrigação criada')
      setDialogOpen(false)
      setEditing(null)
      form.reset()
      invalidate()
    },
    onError: (err) => notifyAxiosError(notify, err, 'Não foi possível guardar a obrigação'),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => developmentObligationService.remove(id),
    onSuccess: () => {
      notify.success('Obrigação eliminada')
      if (selectedId) setSelectedId(null)
      invalidate()
    },
    onError: (err) => notifyAxiosError(notify, err, 'Não foi possível eliminar'),
  })

  const payMutation = useMutation({
    mutationFn: (values: PaymentFormValues) =>
      developmentObligationService.registerPayment(selectedId!, {
        payment_date: values.payment_date,
        amount: values.amount,
        payment_method: values.payment_method,
        bank: values.bank || null,
        reference: values.reference || null,
        notes: values.notes || null,
      }),
    onSuccess: () => {
      notify.success('Pagamento registado')
      setPayOpen(false)
      payForm.reset({
        payment_date: new Date().toISOString().slice(0, 10),
        amount: 0,
        payment_method: 'transferencia',
      })
      invalidate()
    },
    onError: (err) => notifyAxiosError(notify, err, 'Não foi possível registar o pagamento'),
  })

  const uploadMutation = useMutation({
    mutationFn: ({ paymentId, file }: { paymentId: string; file: File }) =>
      developmentObligationService.uploadAttachment(paymentId, file),
    onSuccess: () => {
      notify.success('Anexo carregado')
      invalidate()
    },
    onError: (err) => notifyAxiosError(notify, err, 'Não foi possível carregar o anexo'),
  })

  const openCreate = () => {
    setEditing(null)
    form.reset({
      name: '',
      development_id: developments?.items[0]?.id ?? '',
      description: '',
      status: 'active',
      amount_per_lot: 150000,
    })
    setDialogOpen(true)
  }

  const openEdit = (row: DevelopmentObligation) => {
    setEditing(row)
    form.reset({
      name: row.name,
      development_id: row.development_id,
      description: row.description ?? '',
      status: row.status as 'active' | 'inactive',
      amount_per_lot: Number(row.balance.amount_per_lot),
    })
    setDialogOpen(true)
  }

  const columns: DataTableColumn<DevelopmentObligation>[] = useMemo(
    () => [
      { key: 'name', header: 'Nome', cell: (r) => r.name },
      { key: 'development', header: 'Empreendimento', cell: (r) => r.development_name },
      {
        key: 'status',
        header: 'Estado',
        cell: (r) => (
          <Badge variant={r.status === 'active' ? 'default' : 'secondary'}>{r.status_label}</Badge>
        ),
      },
      {
        key: 'due',
        header: 'Total devido',
        cell: (r) => formatMoney(r.balance.total_due),
      },
      {
        key: 'paid',
        header: 'Pago',
        cell: (r) => formatMoney(r.balance.total_paid),
      },
      {
        key: 'outstanding',
        header: 'Em dívida',
        cell: (r) => formatMoney(r.balance.outstanding),
      },
      {
        key: 'actions',
        header: '',
        cell: (r) => (
          <RowActions
            onEdit={() => openEdit(r)}
            onDelete={() => {
              void (async () => {
                const ok = await confirm({
                  title: 'Eliminar obrigação?',
                  description: 'Esta acção não pode ser desfeita.',
                  destructive: true,
                })
                if (ok) deleteMutation.mutate(r.id)
              })()
            }}
            canEdit
            canDelete
          />
        ),
      },
    ],
    [confirm, deleteMutation],
  )

  const downloadAttachment = async (attachmentId: string, fileName: string) => {
    const token = getAccessToken()
    const response = await fetch(developmentObligationService.attachmentDownloadUrl(attachmentId), {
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

  return (
    <div className="page-stack">
      <PageHeader
        title="Obrigações Financeiras do Empreendimento"
        description="Gestão de obrigações financeiras por empreendimento — cálculo automático por lote vendido."
        actions={
          <Can permission={PERMISSIONS.DEVELOPMENT_OBLIGATIONS_CREATE}>
            <Button onClick={openCreate}>
              <Plus className="mr-2 h-4 w-4" />
              Nova obrigação
            </Button>
          </Can>
        }
      />

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <DataTable
          columns={columns}
          data={data?.items ?? []}
          loading={isLoading}
          getRowId={(row) => row.id}
          emptyTitle="Sem obrigações configuradas"
          emptyDescription="Crie a primeira obrigação financeira do empreendimento."
          onRowClick={(row) => setSelectedId(row.id)}
        />

        <Card>
          <CardHeader>
            <CardTitle>Detalhe e pagamentos</CardTitle>
            <CardDescription>
              {selected ? selected.name : 'Seleccione uma obrigação na lista'}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {!selectedId ? (
              <p className="text-sm text-muted-foreground">
                Seleccione uma obrigação para ver saldo e registar pagamentos.
              </p>
            ) : detailLoading || !selected ? (
              <p className="text-sm text-muted-foreground">A carregar…</p>
            ) : (
              <>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                  <BalanceStat label="Lotes vendidos" value={formatNumber(selected.balance.sold_lots_count)} />
                  <BalanceStat label="Valor por lote" value={formatMoney(selected.balance.amount_per_lot)} />
                  <BalanceStat label="Total devido" value={formatMoney(selected.balance.total_due)} />
                  <BalanceStat label="Total pago" value={formatMoney(selected.balance.total_paid)} />
                  <BalanceStat label="Em dívida" value={formatMoney(selected.balance.outstanding)} />
                  <BalanceStat label="Regra" value={selected.calculation_rule_label} />
                </div>

                <Can permission={PERMISSIONS.DEVELOPMENT_OBLIGATIONS_PAYMENTS}>
                  <Button
                    disabled={selected.status !== 'active' || Number(selected.balance.outstanding) <= 0}
                    onClick={() => {
                      payForm.setValue('amount', Number(selected.balance.outstanding))
                      setPayOpen(true)
                    }}
                  >
                    Registar pagamento
                  </Button>
                </Can>

                <div>
                  <p className="mb-2 text-sm font-semibold">Histórico de pagamentos</p>
                  {paymentsLoading ? (
                    <p className="text-sm text-muted-foreground">A carregar pagamentos…</p>
                  ) : !payments?.length ? (
                    <p className="text-sm text-muted-foreground">Sem pagamentos registados.</p>
                  ) : (
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Data</TableHead>
                          <TableHead>Valor</TableHead>
                          <TableHead>Método</TableHead>
                          <TableHead>Anexos</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {payments.map((payment) => (
                          <TableRow key={payment.id}>
                            <TableCell>{formatDate(payment.payment_date)}</TableCell>
                            <TableCell>{formatMoney(payment.amount)}</TableCell>
                            <TableCell>{payment.payment_method_label}</TableCell>
                            <TableCell>
                              <div className="flex flex-col gap-2">
                                {payment.attachments.map((att) => (
                                  <Button
                                    key={att.id}
                                    variant="link"
                                    className="h-auto justify-start p-0 text-xs"
                                    onClick={() => void downloadAttachment(att.id, att.file_name)}
                                  >
                                    {att.file_name}
                                  </Button>
                                ))}
                                <Can permission={PERMISSIONS.DEVELOPMENT_OBLIGATIONS_ATTACHMENTS}>
                                  <label className="inline-flex cursor-pointer items-center gap-1 text-xs text-primary">
                                    <Upload className="h-3 w-3" />
                                    Anexar ficheiro
                                    <input
                                      type="file"
                                      accept=".pdf,.png,.jpg,.jpeg"
                                      className="hidden"
                                      onChange={(e) => {
                                        const file = e.target.files?.[0]
                                        if (file) {
                                          uploadMutation.mutate({ paymentId: payment.id, file })
                                        }
                                      }}
                                    />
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

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>{editing ? 'Editar obrigação' : 'Nova obrigação'}</DialogTitle>
          </DialogHeader>
          <Form {...form}>
            <form
              className="space-y-4"
              onSubmit={form.handleSubmit((values) => saveMutation.mutate(values))}
            >
              <FormField
                control={form.control}
                name="name"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Nome</FormLabel>
                    <FormControl>
                      <Input {...field} placeholder="Ex.: Vila Cumbula" />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={form.control}
                name="development_id"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Empreendimento</FormLabel>
                    <Select value={field.value} onValueChange={field.onChange}>
                      <FormControl>
                        <SelectTrigger>
                          <SelectValue placeholder="Seleccionar…" />
                        </SelectTrigger>
                      </FormControl>
                      <SelectContent>
                        {developments?.items.map((dev) => (
                          <SelectItem key={dev.id} value={dev.id}>
                            {dev.name}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={form.control}
                name="description"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Descrição</FormLabel>
                    <FormControl>
                      <Textarea {...field} rows={3} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={form.control}
                name="status"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Estado</FormLabel>
                    <Select value={field.value} onValueChange={field.onChange}>
                      <FormControl>
                        <SelectTrigger>
                          <SelectValue />
                        </SelectTrigger>
                      </FormControl>
                      <SelectContent>
                        <SelectItem value="active">Activo</SelectItem>
                        <SelectItem value="inactive">Inactivo</SelectItem>
                      </SelectContent>
                    </Select>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={form.control}
                name="amount_per_lot"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Valor por lote vendido (MZN)</FormLabel>
                    <FormControl>
                      <Input type="number" step="0.01" {...field} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <DialogFooter>
                <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>
                  Cancelar
                </Button>
                <Button type="submit" disabled={saveMutation.isPending}>
                  Guardar
                </Button>
              </DialogFooter>
            </form>
          </Form>
        </DialogContent>
      </Dialog>

      <Dialog open={payOpen} onOpenChange={setPayOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Registar pagamento</DialogTitle>
          </DialogHeader>
          <Form {...payForm}>
            <form
              className="space-y-4"
              onSubmit={payForm.handleSubmit((values) => payMutation.mutate(values))}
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
                    <FormLabel>Valor (MZN)</FormLabel>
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
                    <Select value={field.value} onValueChange={field.onChange}>
                      <FormControl>
                        <SelectTrigger>
                          <SelectValue />
                        </SelectTrigger>
                      </FormControl>
                      <SelectContent>
                        <SelectItem value="numerario">Numerário</SelectItem>
                        <SelectItem value="transferencia">Transferência</SelectItem>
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
                name="bank"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Banco</FormLabel>
                    <FormControl>
                      <Input {...field} />
                    </FormControl>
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
                    <FormMessage />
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
                      <Textarea {...field} rows={2} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <DialogFooter>
                <Button type="button" variant="outline" onClick={() => setPayOpen(false)}>
                  Cancelar
                </Button>
                <Button type="submit" disabled={payMutation.isPending}>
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

function BalanceStat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border p-3">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="text-lg font-semibold">{value}</p>
    </div>
  )
}
