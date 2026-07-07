import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Plus } from 'lucide-react'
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { notify } from '@/lib/notify'
import { formatNumber } from '@/lib/utils'
import { developmentService, lotService } from '@/services/resources'
import type { Lot } from '@/types/lot'
import { LOT_STATUS_LABELS, LOT_STATUSES, LOT_TYPE_LABELS, LOT_TYPES } from '@/types/lot'
import { PERMISSIONS } from '@/types/auth'

const schema = z.object({
  development_id: z.string().min(1, 'Selecione o empreendimento'),
  lot_number: z.string().min(1, 'Obrigatório'),
  block: z.string().optional(),
  lot_type: z.string().min(1),
  area: z.coerce.number().positive('Área inválida'),
  price: z.coerce.number().min(0, 'Preço inválido'),
  status: z.string().min(1),
})

type FormValues = z.infer<typeof schema>

function formatMetical(value: string | number) {
  const num = typeof value === 'string' ? Number(value) : value
  return `${formatNumber(num)} MT`
}

export function LotsPage() {
  const confirm = useConfirm()
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [developmentFilter, setDevelopmentFilter] = useState<string>('all')
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editing, setEditing] = useState<Lot | null>(null)

  const { data: developments } = useQuery({
    queryKey: ['developments', 'all'],
    queryFn: () => developmentService.list({ limit: 200 }),
  })

  const { data, isLoading } = useQuery({
    queryKey: ['lots', search, developmentFilter],
    queryFn: () =>
      lotService.list({
        search: search || undefined,
        development_id: developmentFilter === 'all' ? undefined : developmentFilter,
        limit: 200,
      }),
  })

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      development_id: '',
      lot_number: '',
      block: '',
      lot_type: 'residential',
      area: 0,
      price: 0,
      status: 'available',
    },
  })

  const saveMutation = useMutation({
    mutationFn: async (values: FormValues) => {
      if (editing) {
        const { development_id: _, ...rest } = values
        return lotService.update(editing.id, rest)
      }
      return lotService.create(values)
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['lots'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard'] })
      notify.success(editing ? 'Lote atualizado' : 'Lote criado')
      setDialogOpen(false)
      setEditing(null)
      form.reset()
    },
    onError: () => notify.error('Não foi possível guardar o lote'),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => lotService.remove(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['lots'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard'] })
      notify.success('Lote eliminado')
    },
    onError: () => notify.error('Não foi possível eliminar o lote'),
  })

  const openCreate = () => {
    setEditing(null)
    form.reset({
      development_id: developmentFilter !== 'all' ? developmentFilter : '',
      lot_number: '',
      block: '',
      lot_type: 'residential',
      area: 0,
      price: 0,
      status: 'available',
    })
    setDialogOpen(true)
  }

  const openEdit = (lot: Lot) => {
    setEditing(lot)
    form.reset({
      development_id: lot.development_id,
      lot_number: lot.lot_number,
      block: lot.block ?? '',
      lot_type: lot.lot_type,
      area: Number(lot.area),
      price: Number(lot.price),
      status: lot.status,
    })
    setDialogOpen(true)
  }

  const handleDelete = async (lot: Lot) => {
    const ok = await confirm({
      title: 'Eliminar lote?',
      description: `Lote ${lot.lot_number} será removido.`,
      destructive: true,
      confirmText: 'Eliminar',
    })
    if (ok) deleteMutation.mutate(lot.id)
  }

  const columns: DataTableColumn<Lot>[] = useMemo(
    () => [
      {
        key: 'code',
        header: 'Código',
        cell: (l) => (
          <span className="font-semibold">
            {l.development_code ? `${l.development_code}-${l.lot_number}` : l.lot_number}
          </span>
        ),
      },
      { key: 'block', header: 'Quadra', cell: (l) => l.block ?? '—' },
      { key: 'number', header: 'Número', cell: (l) => l.lot_number },
      { key: 'area', header: 'Área', align: 'right', cell: (l) => `${formatNumber(Number(l.area))} m²` },
      { key: 'type', header: 'Tipo', cell: (l) => LOT_TYPE_LABELS[l.lot_type] ?? l.lot_type },
      { key: 'price', header: 'Preço', align: 'right', cell: (l) => formatMetical(l.price) },
      {
        key: 'status',
        header: 'Estado',
        align: 'right',
        cell: (l) => (
          <Badge variant={l.status === 'sold' ? 'success' : l.status === 'reserved' ? 'warning' : 'secondary'}>
            {LOT_STATUS_LABELS[l.status] ?? l.status}
          </Badge>
        ),
      },
      { key: 'development', header: 'Empreendimento', cell: (l) => l.development_name ?? '—' },
      {
        key: 'actions',
        header: '',
        align: 'right',
        cell: (l) => <RowActions onEdit={() => openEdit(l)} onDelete={() => handleDelete(l)} />,
      },
    ],
    []
  )

  return (
    <div className="space-y-6">
      <PageHeader
        title="Lotes"
        description="Gestão de lotes por empreendimento."
        actions={
          <Can permission={PERMISSIONS.LOTS_CREATE}>
            <Button size="sm" onClick={openCreate}>
              <Plus className="h-4 w-4" />
              Novo lote
            </Button>
          </Can>
        }
      />

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchInput value={search} onChange={setSearch} placeholder="Pesquisar lote ou quadra..." />
        <Select value={developmentFilter} onValueChange={setDevelopmentFilter}>
          <SelectTrigger className="w-full sm:w-64">
            <SelectValue placeholder="Empreendimento" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todos os empreendimentos</SelectItem>
            {developments?.items.map((d) => (
              <SelectItem key={d.id} value={d.id}>{d.name}</SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        loading={isLoading}
        getRowId={(l) => l.id}
        emptyTitle="Sem lotes"
        emptyDescription="Cadastre o primeiro lote."
      />

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>{editing ? 'Editar lote' : 'Novo lote'}</DialogTitle>
          </DialogHeader>
          <Form {...form}>
            <form onSubmit={form.handleSubmit((v) => saveMutation.mutate(v))} className="space-y-4">
              {!editing && (
                <FormField control={form.control} name="development_id" render={({ field }) => (
                  <FormItem>
                    <FormLabel>Empreendimento</FormLabel>
                    <Select value={field.value} onValueChange={field.onChange}>
                      <FormControl><SelectTrigger><SelectValue placeholder="Selecione" /></SelectTrigger></FormControl>
                      <SelectContent>
                        {developments?.items.map((d) => (
                          <SelectItem key={d.id} value={d.id}>{d.name}</SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                    <FormMessage />
                  </FormItem>
                )} />
              )}
              <div className="grid grid-cols-2 gap-4">
                <FormField control={form.control} name="block" render={({ field }) => (
                  <FormItem><FormLabel>Quadra</FormLabel><FormControl><Input {...field} /></FormControl></FormItem>
                )} />
                <FormField control={form.control} name="lot_number" render={({ field }) => (
                  <FormItem><FormLabel>Número</FormLabel><FormControl><Input {...field} /></FormControl><FormMessage /></FormItem>
                )} />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <FormField control={form.control} name="lot_type" render={({ field }) => (
                  <FormItem>
                    <FormLabel>Tipo</FormLabel>
                    <Select value={field.value} onValueChange={field.onChange}>
                      <FormControl><SelectTrigger><SelectValue /></SelectTrigger></FormControl>
                      <SelectContent>
                        {LOT_TYPES.map((t) => (
                          <SelectItem key={t} value={t}>{LOT_TYPE_LABELS[t]}</SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </FormItem>
                )} />
                <FormField control={form.control} name="status" render={({ field }) => (
                  <FormItem>
                    <FormLabel>Estado</FormLabel>
                    <Select value={field.value} onValueChange={field.onChange}>
                      <FormControl><SelectTrigger><SelectValue /></SelectTrigger></FormControl>
                      <SelectContent>
                        {LOT_STATUSES.map((s) => (
                          <SelectItem key={s} value={s}>{LOT_STATUS_LABELS[s]}</SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </FormItem>
                )} />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <FormField control={form.control} name="area" render={({ field }) => (
                  <FormItem><FormLabel>Área (m²)</FormLabel><FormControl><Input type="number" {...field} /></FormControl><FormMessage /></FormItem>
                )} />
                <FormField control={form.control} name="price" render={({ field }) => (
                  <FormItem><FormLabel>Preço (MT)</FormLabel><FormControl><Input type="number" {...field} /></FormControl><FormMessage /></FormItem>
                )} />
              </div>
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
