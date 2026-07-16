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
import { notify } from '@/lib/notify'
import { clientService } from '@/services/resources'
import type { Client } from '@/types/client'
import { PERMISSIONS } from '@/types/auth'

const schema = z.object({
  client_number: z.string().min(2, 'Obrigatório').optional().or(z.literal('')),
  full_name: z.string().min(2, 'Obrigatório'),
  document_type: z.string().optional(),
  document_number: z.string().optional(),
  tax_number: z.string().optional(),
  email: z.string().email('E-mail inválido').optional().or(z.literal('')),
  phone: z.string().optional(),
  address: z.string().optional(),
  city: z.string().optional(),
  notes: z.string().optional(),
})

type FormValues = z.infer<typeof schema>

export function ClientsPage() {
  const confirm = useConfirm()
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editing, setEditing] = useState<Client | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['clients', search],
    queryFn: () => clientService.list({ search: search || undefined, limit: 100 }),
  })

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      client_number: '',
      full_name: '',
      document_type: '',
      document_number: '',
      tax_number: '',
      email: '',
      phone: '',
      address: '',
      city: '',
      notes: '',
    },
  })

  const saveMutation = useMutation({
    mutationFn: async (values: FormValues) => {
      const payload = {
        ...values,
        client_number: values.client_number?.trim() || undefined,
        email: values.email || undefined,
        country: DEFAULT_COUNTRY,
        is_active: true,
      }
      if (editing) return clientService.update(editing.id, payload)
      return clientService.create(payload)
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['clients'] })
      notify.success(editing ? 'Cliente atualizado' : 'Cliente criado')
      setDialogOpen(false)
      setEditing(null)
      form.reset()
    },
    onError: () => notify.error('Não foi possível guardar o cliente'),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => clientService.remove(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['clients'] })
      notify.success('Cliente eliminado')
    },
    onError: () => notify.error('Não foi possível eliminar o cliente'),
  })

  const openCreate = () => {
    setEditing(null)
    form.reset()
    setDialogOpen(true)
  }

  const openEdit = (client: Client) => {
    setEditing(client)
    form.reset({
      client_number: client.client_number,
      full_name: client.full_name,
      document_type: client.document_type ?? '',
      document_number: client.document_number ?? '',
      tax_number: client.tax_number ?? '',
      email: client.email ?? '',
      phone: client.phone ?? '',
      address: client.address ?? '',
      city: client.city ?? '',
      notes: client.notes ?? '',
    })
    setDialogOpen(true)
  }

  const handleDelete = async (client: Client) => {
    const ok = await confirm({
      title: 'Eliminar cliente?',
      description: `${client.full_name} será removido do sistema.`,
      destructive: true,
      confirmText: 'Eliminar',
    })
    if (ok) deleteMutation.mutate(client.id)
  }

  const columns: DataTableColumn<Client>[] = useMemo(
    () => [
      { key: 'number', header: 'Nº', cell: (c) => <span className="font-medium">{c.client_number}</span> },
      { key: 'name', header: 'Nome', cell: (c) => c.full_name },
      { key: 'document', header: 'Documento', cell: (c) => c.document_number ?? '—' },
      { key: 'phone', header: 'Telefone', cell: (c) => c.phone ?? '—' },
      { key: 'city', header: 'Cidade', cell: (c) => c.city ?? '—' },
      {
        key: 'status',
        header: 'Estado',
        align: 'right',
        cell: (c) => (
          <Badge variant={c.is_active ? 'success' : 'secondary'}>
            {c.is_active ? 'Ativo' : 'Inativo'}
          </Badge>
        ),
      },
      {
        key: 'actions',
        header: '',
        align: 'right',
        cell: (c) => (
          <RowActions
            canEdit
            canDelete
            onEdit={() => openEdit(c)}
            onDelete={() => handleDelete(c)}
          />
        ),
      },
    ],
    []
  )

  return (
    <div className="space-y-6">
      <PageHeader
        title="Clientes"
        description="Cadastro e gestão da carteira de clientes."
        actions={
          <Can permission={PERMISSIONS.CLIENTS_CREATE}>
            <Button size="sm" onClick={openCreate}>
              <Plus className="h-4 w-4" />
              Novo cliente
            </Button>
          </Can>
        }
      />

      <SearchInput value={search} onChange={setSearch} placeholder="Pesquisar por nome ou número..." />

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        loading={isLoading}
        getRowId={(c) => c.id}
        emptyTitle="Sem clientes"
        emptyDescription="Cadastre o primeiro cliente do empreendimento."
      />

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>{editing ? 'Editar cliente' : 'Novo cliente'}</DialogTitle>
          </DialogHeader>
          <Form {...form}>
            <form onSubmit={form.handleSubmit((v) => saveMutation.mutate(v))} className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <FormField control={form.control} name="client_number" render={({ field }) => (
                  <FormItem>
                    <FormLabel>{editing ? 'Número' : 'Número (opcional)'}</FormLabel>
                    <FormControl>
                      <Input {...field} placeholder={editing ? undefined : 'Gerado automaticamente'} disabled={!!editing} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )} />
                <FormField control={form.control} name="full_name" render={({ field }) => (
                  <FormItem><FormLabel>Nome completo</FormLabel><FormControl><Input {...field} /></FormControl><FormMessage /></FormItem>
                )} />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <FormField control={form.control} name="document_type" render={({ field }) => (
                  <FormItem><FormLabel>Tipo documento</FormLabel><FormControl><Input {...field} /></FormControl></FormItem>
                )} />
                <FormField control={form.control} name="document_number" render={({ field }) => (
                  <FormItem><FormLabel>Nº documento</FormLabel><FormControl><Input {...field} /></FormControl></FormItem>
                )} />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <FormField control={form.control} name="email" render={({ field }) => (
                  <FormItem><FormLabel>E-mail</FormLabel><FormControl><Input type="email" {...field} /></FormControl><FormMessage /></FormItem>
                )} />
                <FormField control={form.control} name="phone" render={({ field }) => (
                  <FormItem><FormLabel>Telefone</FormLabel><FormControl><Input {...field} /></FormControl></FormItem>
                )} />
              </div>
              <FormField control={form.control} name="address" render={({ field }) => (
                <FormItem><FormLabel>Morada</FormLabel><FormControl><Input {...field} /></FormControl></FormItem>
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
