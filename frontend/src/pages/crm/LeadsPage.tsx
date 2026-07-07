import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Plus } from 'lucide-react'
import { DataTable, type DataTableColumn } from '@/components/common/DataTable'
import { PageHeader } from '@/components/common/PageHeader'
import { LeadDetailSheet } from '@/components/crm/LeadDetailSheet'
import { RowActions } from '@/components/crud/RowActions'
import { SearchInput } from '@/components/crud/SearchInput'
import { Can } from '@/components/auth/Can'
import { useConfirm } from '@/components/providers/ConfirmProvider'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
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
import { notify } from '@/lib/notify'
import { formatNumber } from '@/lib/utils'
import { developmentService } from '@/services/resources'
import { leadService } from '@/services/crm'
import {
  LEAD_ORIGIN_LABELS,
  LEAD_PIPELINE_ORDER,
  LEAD_STATUS_LABELS,
  type Lead,
} from '@/types/crm'
import { PERMISSIONS } from '@/types/auth'

const schema = z.object({
  full_name: z.string().min(2, 'Obrigatório'),
  email: z.string().email('E-mail inválido').optional().or(z.literal('')),
  phone: z.string().optional(),
  origin: z.string().min(1, 'Obrigatório'),
  interest: z.string().optional(),
  budget: z.union([z.coerce.number().min(0), z.literal('')]).optional(),
  development_id: z.string().optional(),
  notes: z.string().optional(),
})

type FormValues = z.infer<typeof schema>

export function LeadsPage() {
  const confirm = useConfirm()
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<string>('')
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editing, setEditing] = useState<Lead | null>(null)
  const [detailLead, setDetailLead] = useState<Lead | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['crm', 'leads', search, statusFilter],
    queryFn: () =>
      leadService.list({
        search: search || undefined,
        status: statusFilter || undefined,
        limit: 100,
      }),
  })

  const { data: developments } = useQuery({
    queryKey: ['developments', 'all'],
    queryFn: () => developmentService.list({ limit: 100 }),
  })

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { full_name: '', email: '', phone: '', origin: 'walk_in', interest: '', budget: undefined, notes: '' },
  })

  const saveMutation = useMutation({
    mutationFn: async (values: FormValues) => {
      const payload = {
        ...values,
        email: values.email || undefined,
        budget: values.budget ? Number(values.budget) : undefined,
        development_id: values.development_id || null,
      }
      if (editing) return leadService.update(editing.id, payload)
      return leadService.create({ ...payload, status: 'new' })
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['crm'] })
      notify.success(editing ? 'Lead atualizado' : 'Lead criado')
      setDialogOpen(false)
      setEditing(null)
      form.reset()
    },
    onError: () => notify.error('Não foi possível guardar o lead'),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => leadService.remove(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['crm'] })
      notify.success('Lead eliminado')
    },
    onError: () => notify.error('Não foi possível eliminar o lead'),
  })

  const openCreate = () => {
    setEditing(null)
    form.reset({ full_name: '', email: '', phone: '', origin: 'walk_in', interest: '', notes: '' })
    setDialogOpen(true)
  }

  const openEdit = (lead: Lead) => {
    setEditing(lead)
    form.reset({
      full_name: lead.full_name,
      email: lead.email ?? '',
      phone: lead.phone ?? '',
      origin: lead.origin,
      interest: lead.interest ?? '',
      budget: lead.budget ? Number(lead.budget) : undefined,
      development_id: lead.development_id ?? undefined,
      notes: lead.notes ?? '',
    })
    setDialogOpen(true)
  }

  const handleDelete = async (lead: Lead) => {
    const ok = await confirm({
      title: 'Eliminar lead?',
      description: `${lead.full_name} será removido do CRM.`,
      destructive: true,
      confirmText: 'Eliminar',
    })
    if (ok) deleteMutation.mutate(lead.id)
  }

  const columns: DataTableColumn<Lead>[] = useMemo(
    () => [
      { key: 'number', header: 'Nº', cell: (l) => <span className="font-medium">{l.lead_number}</span> },
      { key: 'name', header: 'Nome', cell: (l) => l.full_name },
      { key: 'origin', header: 'Origem', cell: (l) => LEAD_ORIGIN_LABELS[l.origin] ?? l.origin },
      { key: 'interest', header: 'Interesse', cell: (l) => l.interest ?? '—' },
      {
        key: 'budget',
        header: 'Orçamento',
        align: 'right',
        cell: (l) => (l.budget ? `${formatNumber(Number(l.budget))} MT` : '—'),
      },
      {
        key: 'status',
        header: 'Estado',
        align: 'right',
        cell: (l) => <Badge variant="secondary">{LEAD_STATUS_LABELS[l.status]}</Badge>,
      },
      {
        key: 'actions',
        header: '',
        align: 'right',
        cell: (l) => (
          <RowActions
            onEdit={() => openEdit(l)}
            onDelete={() => handleDelete(l)}
          />
        ),
      },
    ],
    []
  )

  return (
    <div className="space-y-6">
      <PageHeader
        title="Leads"
        description="Gestão de leads comerciais — todo comprador começa aqui."
        actions={
          <Can permission={PERMISSIONS.LEADS_CREATE}>
            <Button size="sm" onClick={openCreate}>
              <Plus className="h-4 w-4" />
              Novo lead
            </Button>
          </Can>
        }
      />

      <div className="flex flex-wrap gap-3">
        <SearchInput value={search} onChange={setSearch} placeholder="Pesquisar por nome, email ou telefone..." />
        <Select value={statusFilter || 'all'} onValueChange={(v) => setStatusFilter(v === 'all' ? '' : v)}>
          <SelectTrigger className="w-48"><SelectValue placeholder="Estado" /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todos os estados</SelectItem>
            {LEAD_PIPELINE_ORDER.map((s) => (
              <SelectItem key={s} value={s}>{LEAD_STATUS_LABELS[s]}</SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        loading={isLoading}
        getRowId={(l) => l.id}
        onRowClick={(l) => setDetailLead(l)}
        emptyTitle="Sem leads"
        emptyDescription="Cadastre o primeiro lead comercial."
      />

      <LeadDetailSheet lead={detailLead} open={!!detailLead} onOpenChange={(o) => !o && setDetailLead(null)} />

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>{editing ? 'Editar lead' : 'Novo lead'}</DialogTitle>
          </DialogHeader>
          <Form {...form}>
            <form onSubmit={form.handleSubmit((v) => saveMutation.mutate(v))} className="space-y-4">
              <FormField control={form.control} name="full_name" render={({ field }) => (
                <FormItem><FormLabel>Nome completo</FormLabel><FormControl><Input {...field} /></FormControl><FormMessage /></FormItem>
              )} />
              <div className="grid grid-cols-2 gap-4">
                <FormField control={form.control} name="email" render={({ field }) => (
                  <FormItem><FormLabel>E-mail</FormLabel><FormControl><Input type="email" {...field} /></FormControl><FormMessage /></FormItem>
                )} />
                <FormField control={form.control} name="phone" render={({ field }) => (
                  <FormItem><FormLabel>Telefone</FormLabel><FormControl><Input {...field} /></FormControl></FormItem>
                )} />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <FormField control={form.control} name="origin" render={({ field }) => (
                  <FormItem>
                    <FormLabel>Origem</FormLabel>
                    <Select value={field.value} onValueChange={field.onChange}>
                      <FormControl><SelectTrigger><SelectValue /></SelectTrigger></FormControl>
                      <SelectContent>
                        {Object.entries(LEAD_ORIGIN_LABELS).map(([k, v]) => (
                          <SelectItem key={k} value={k}>{v}</SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </FormItem>
                )} />
                <FormField control={form.control} name="budget" render={({ field }) => (
                  <FormItem><FormLabel>Orçamento (MT)</FormLabel><FormControl><Input type="number" {...field} /></FormControl></FormItem>
                )} />
              </div>
              <FormField control={form.control} name="development_id" render={({ field }) => (
                <FormItem>
                  <FormLabel>Empreendimento de interesse</FormLabel>
                  <Select value={field.value ?? ''} onValueChange={field.onChange}>
                    <FormControl><SelectTrigger><SelectValue placeholder="Opcional" /></SelectTrigger></FormControl>
                    <SelectContent>
                      {(developments?.items ?? []).map((d) => (
                        <SelectItem key={d.id} value={d.id}>{d.name}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </FormItem>
              )} />
              <FormField control={form.control} name="interest" render={({ field }) => (
                <FormItem><FormLabel>Interesse</FormLabel><FormControl><Input placeholder="Ex.: Lote residencial Vila Cumbula" {...field} /></FormControl></FormItem>
              )} />
              <FormField control={form.control} name="notes" render={({ field }) => (
                <FormItem><FormLabel>Notas</FormLabel><FormControl><Textarea {...field} /></FormControl></FormItem>
              )} />
              <DialogFooter>
                <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>Cancelar</Button>
                <Button type="submit" loading={saveMutation.isPending}>Guardar</Button>
              </DialogFooter>
            </form>
          </Form>
        </DialogContent>
      </Dialog>
    </div>
  )
}
