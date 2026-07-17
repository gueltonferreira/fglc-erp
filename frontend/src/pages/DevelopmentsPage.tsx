import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Plus } from 'lucide-react'
import { DEFAULT_COUNTRY } from '@/lib/locale'
import { DataTable, type DataTableColumn } from '@/components/common/DataTable'
import { PageHeader } from '@/components/common/PageHeader'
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
import { api } from '@/services/api'
import { developmentService } from '@/services/resources'
import type { Development } from '@/types/development'
import { PERMISSIONS } from '@/types/auth'

const schema = z.object({
  code: z.string().min(2, 'Obrigatório'),
  name: z.string().min(2, 'Obrigatório'),
  description: z.string().optional(),
  city: z.string().optional(),
  province: z.string().optional(),
  status: z.string().min(1, 'Obrigatório'),
})

type FormValues = z.infer<typeof schema>

const STATUS_LABELS: Record<string, string> = {
  planning: 'Planeamento',
  selling: 'Comercialização',
  completed: 'Concluído',
  cancelled: 'Cancelado',
}

export function DevelopmentsPage() {
  const confirm = useConfirm()
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editing, setEditing] = useState<Development | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['developments', search],
    queryFn: () => developmentService.list({ search: search || undefined, limit: 100 }),
  })

  const { data: platformCaps } = useQuery({
    queryKey: ['platform', 'capabilities'],
    queryFn: () =>
      api
        .get<{ development_create_requires_zentra_approval?: boolean }>('/platform/capabilities')
        .then((r) => r.data),
  })
  const requiresZentraApproval =
    platformCaps?.development_create_requires_zentra_approval ?? true

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { code: '', name: '', description: '', city: '', province: '', status: 'planning' },
  })

  const saveMutation = useMutation({
    mutationFn: async (values: FormValues) => {
      const payload = { ...values, country: DEFAULT_COUNTRY, is_active: true }
      if (editing) return developmentService.update(editing.id, payload)
      return developmentService.create(payload)
    },
    onSuccess: (result) => {
      queryClient.invalidateQueries({ queryKey: ['developments'] })
      queryClient.invalidateQueries({ queryKey: ['approvals'] })
      if (!editing && result && typeof result === 'object' && 'approval_status' in result) {
        const pending = result as { reference_number?: string | null; message?: string }
        notify.success(
          pending.reference_number
            ? `Pedido enviado para aprovação Zentra (${pending.reference_number})`
            : 'Pedido de empreendimento enviado para aprovação Zentra',
        )
      } else {
        notify.success(editing ? 'Empreendimento atualizado' : 'Empreendimento criado')
      }
      setDialogOpen(false)
      setEditing(null)
      form.reset()
    },
    onError: () =>
      notify.error(
        editing
          ? 'Não foi possível guardar o empreendimento'
          : 'Não foi possível solicitar o empreendimento',
      ),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => developmentService.remove(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['developments'] })
      notify.success('Empreendimento eliminado')
    },
    onError: () => notify.error('Não foi possível eliminar o empreendimento'),
  })

  const openCreate = () => {
    setEditing(null)
    form.reset({ code: '', name: '', description: '', city: '', province: '', status: 'planning' })
    setDialogOpen(true)
  }

  const openEdit = (item: Development) => {
    setEditing(item)
    form.reset({
      code: item.code,
      name: item.name,
      description: item.description ?? '',
      city: item.city ?? '',
      province: item.province ?? '',
      status: item.status,
    })
    setDialogOpen(true)
  }

  const handleDelete = async (item: Development) => {
    const ok = await confirm({
      title: 'Eliminar empreendimento?',
      description: `${item.name} será removido. Só é possível se não houver lotes associados.`,
      destructive: true,
      confirmText: 'Eliminar',
    })
    if (ok) deleteMutation.mutate(item.id)
  }

  const columns: DataTableColumn<Development>[] = useMemo(
    () => [
      { key: 'code', header: 'Código', cell: (d) => <span className="font-semibold">{d.code}</span> },
      { key: 'name', header: 'Nome', cell: (d) => d.name },
      { key: 'city', header: 'Cidade', cell: (d) => d.city ?? '—' },
      { key: 'lots', header: 'Lotes', align: 'right', cell: (d) => d.lots_count },
      {
        key: 'status',
        header: 'Estado',
        align: 'right',
        cell: (d) => <Badge variant="secondary">{STATUS_LABELS[d.status] ?? d.status}</Badge>,
      },
      {
        key: 'actions',
        header: '',
        align: 'right',
        cell: (d) => <RowActions onEdit={() => openEdit(d)} onDelete={() => handleDelete(d)} />,
      },
    ],
    []
  )

  return (
    <div className="space-y-6">
      <PageHeader
        title="Empreendimentos"
        description={
          requiresZentraApproval
            ? 'Gestão dos empreendimentos. Novos empreendimentos requerem aprovação Zentra.'
            : 'Gestão dos empreendimentos e quadras.'
        }
        actions={
          <Can permission={PERMISSIONS.DEVELOPMENTS_CREATE}>
            <Button size="sm" onClick={openCreate}>
              <Plus className="h-4 w-4" />
              {requiresZentraApproval ? 'Solicitar empreendimento' : 'Novo empreendimento'}
            </Button>
          </Can>
        }
      />

      <SearchInput value={search} onChange={setSearch} placeholder="Pesquisar por código ou nome..." />

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        loading={isLoading}
        getRowId={(d) => d.id}
        emptyTitle="Sem empreendimentos"
        emptyDescription={
          requiresZentraApproval
            ? 'Solicite o primeiro empreendimento para aprovação Zentra.'
            : 'Crie o primeiro empreendimento para começar a registar lotes.'
        }
      />

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>
              {editing
                ? 'Editar empreendimento'
                : requiresZentraApproval
                  ? 'Solicitar empreendimento'
                  : 'Novo empreendimento'}
            </DialogTitle>
          </DialogHeader>
          <Form {...form}>
            <form onSubmit={form.handleSubmit((v) => saveMutation.mutate(v))} className="space-y-4">
              {!editing && requiresZentraApproval && (
                <p className="text-sm text-muted-foreground">
                  O pedido fica pendente até um administrador Zentra (PLATFORM_ADMIN) aprovar.
                  Administradores FGLC não podem criar empreendimentos directamente.
                </p>
              )}
              <div className="grid grid-cols-2 gap-4">
                <FormField control={form.control} name="code" render={({ field }) => (
                  <FormItem><FormLabel>Código</FormLabel><FormControl><Input {...field} disabled={!!editing} /></FormControl><FormMessage /></FormItem>
                )} />
                <FormField control={form.control} name="name" render={({ field }) => (
                  <FormItem><FormLabel>Nome</FormLabel><FormControl><Input {...field} /></FormControl><FormMessage /></FormItem>
                )} />
              </div>
              <FormField control={form.control} name="status" render={({ field }) => (
                <FormItem>
                  <FormLabel>Estado</FormLabel>
                  <Select value={field.value} onValueChange={field.onChange}>
                    <FormControl><SelectTrigger><SelectValue /></SelectTrigger></FormControl>
                    <SelectContent>
                      {Object.entries(STATUS_LABELS).map(([value, label]) => (
                        <SelectItem key={value} value={value}>{label}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <FormMessage />
                </FormItem>
              )} />
              <div className="grid grid-cols-2 gap-4">
                <FormField control={form.control} name="city" render={({ field }) => (
                  <FormItem><FormLabel>Cidade</FormLabel><FormControl><Input {...field} /></FormControl></FormItem>
                )} />
                <FormField control={form.control} name="province" render={({ field }) => (
                  <FormItem><FormLabel>Província</FormLabel><FormControl><Input {...field} /></FormControl></FormItem>
                )} />
              </div>
              <FormField control={form.control} name="description" render={({ field }) => (
                <FormItem><FormLabel>Descrição</FormLabel><FormControl><Textarea {...field} /></FormControl></FormItem>
              )} />
              <DialogFooter>
                <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>Cancelar</Button>
                <Button type="submit" loading={saveMutation.isPending}>
                  {editing
                    ? 'Guardar'
                    : requiresZentraApproval
                      ? 'Enviar para aprovação'
                      : 'Criar empreendimento'}
                </Button>
              </DialogFooter>
            </form>
          </Form>
        </DialogContent>
      </Dialog>
    </div>
  )
}
