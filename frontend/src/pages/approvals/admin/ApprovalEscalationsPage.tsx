import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Plus, RefreshCw } from 'lucide-react'
import { Can } from '@/components/auth/Can'
import { DataTable, type DataTableColumn } from '@/components/common/DataTable'
import { PageHeader } from '@/components/common/PageHeader'
import { SearchInput } from '@/components/crud/SearchInput'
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
import { Switch } from '@/components/ui/switch'
import { Textarea } from '@/components/ui/textarea'
import { notify } from '@/lib/notify'
import {
  approvalsService,
  type EscalationLevelInput,
  type EscalationPath,
} from '@/services/approvals'
import { RESOLVER_TYPE_LABELS } from '@/types/approvals'
import { PERMISSIONS } from '@/types/auth'

const createSchema = z.object({
  code: z.string().min(2, 'Obrigatório'),
  name: z.string().min(2, 'Obrigatório'),
  description: z.string().optional(),
  is_active: z.boolean(),
})

type CreateValues = z.infer<typeof createSchema>

const defaultLevel = (): EscalationLevelInput => ({
  level_order: 1,
  resolver_type: 'role',
  resolver_value: 'diretor',
  sla_minutes: 240,
})

export function ApprovalEscalationsPage() {
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [dialogOpen, setDialogOpen] = useState(false)
  const [levels, setLevels] = useState<EscalationLevelInput[]>([defaultLevel()])

  const { data: paths = [], isLoading } = useQuery({
    queryKey: ['approvals', 'escalation-paths'],
    queryFn: () => approvalsService.listEscalationPaths(),
  })

  const form = useForm<CreateValues>({
    resolver: zodResolver(createSchema),
    defaultValues: {
      code: '',
      name: '',
      description: '',
      is_active: true,
    },
  })

  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase()
    if (!term) return paths
    return paths.filter(
      (p) =>
        p.name.toLowerCase().includes(term) ||
        p.code.toLowerCase().includes(term) ||
        (p.description ?? '').toLowerCase().includes(term)
    )
  }, [paths, search])

  const saveMutation = useMutation({
    mutationFn: (values: CreateValues) =>
      approvalsService.createEscalationPath({
        ...values,
        description: values.description || null,
        levels: levels.map((l, i) => ({ ...l, level_order: i + 1 })),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['approvals', 'escalation-paths'] })
      notify.success('Path de escalada criado')
      setDialogOpen(false)
      form.reset()
      setLevels([defaultLevel()])
    },
    onError: (err: { response?: { data?: { detail?: string } } }) => {
      notify.error(err.response?.data?.detail ?? 'Não foi possível criar o path')
    },
  })

  const slaMutation = useMutation({
    mutationFn: () => approvalsService.processSla(),
    onSuccess: (result) => {
      queryClient.invalidateQueries({ queryKey: ['approvals'] })
      notify.success(result.message)
    },
    onError: () => notify.error('Não foi possível processar SLA'),
  })

  const columns: DataTableColumn<EscalationPath>[] = [
    {
      key: 'code',
      header: 'Código',
      cell: (row) => (
        <div>
          <p className="font-medium">{row.code}</p>
          {row.description && (
            <p className="text-xs text-muted-foreground">{row.description}</p>
          )}
        </div>
      ),
    },
    { key: 'name', header: 'Nome', cell: (row) => row.name },
    {
      key: 'levels',
      header: 'Níveis',
      cell: (row) => (
        <div className="space-y-1">
          {row.levels.map((level) => (
            <p key={level.id} className="text-sm">
              {level.level_order}. {RESOLVER_TYPE_LABELS[level.resolver_type] ?? level.resolver_type}:{' '}
              {level.resolver_value}
              {level.sla_minutes ? ` (${level.sla_minutes} min)` : ''}
            </p>
          ))}
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Estado',
      cell: (row) => (
        <Badge variant={row.is_active ? 'default' : 'secondary'}>
          {row.is_active ? 'Activo' : 'Inactivo'}
        </Badge>
      ),
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title="Paths de Escalada"
        description="Defina níveis de escalada quando o SLA expira."
        actions={
          <Can permission={PERMISSIONS.APPROVALS_MANAGE}>
            <Button
              variant="outline"
              onClick={() => slaMutation.mutate()}
              disabled={slaMutation.isPending}
            >
              <RefreshCw className="mr-2 h-4 w-4" />
              Processar SLA
            </Button>
            <Button onClick={() => setDialogOpen(true)}>
              <Plus className="mr-2 h-4 w-4" />
              Novo path
            </Button>
          </Can>
        }
      />

      <SearchInput value={search} onChange={setSearch} placeholder="Pesquisar paths…" />

      <DataTable
        columns={columns}
        data={filtered}
        loading={isLoading}
        getRowId={(row) => row.id}
        emptyTitle="Nenhum path de escalada configurado."
      />

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>Novo path de escalada</DialogTitle>
          </DialogHeader>
          <Form {...form}>
            <form
              className="space-y-4"
              onSubmit={form.handleSubmit((values) => saveMutation.mutate(values))}
            >
              <FormField
                control={form.control}
                name="code"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Código</FormLabel>
                    <FormControl>
                      <Input {...field} placeholder="default_managerial" />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={form.control}
                name="name"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Nome</FormLabel>
                    <FormControl>
                      <Input {...field} />
                    </FormControl>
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
                      <Textarea {...field} rows={2} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={form.control}
                name="is_active"
                render={({ field }) => (
                  <FormItem className="flex items-center gap-2 space-y-0">
                    <FormControl>
                      <Switch checked={field.value} onCheckedChange={field.onChange} />
                    </FormControl>
                    <FormLabel>Activo</FormLabel>
                  </FormItem>
                )}
              />

              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <FormLabel>Níveis</FormLabel>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      setLevels((prev) => [
                        ...prev,
                        { ...defaultLevel(), level_order: prev.length + 1 },
                      ])
                    }
                  >
                    Adicionar nível
                  </Button>
                </div>
                {levels.map((level, index) => (
                  <div key={index} className="grid gap-2 rounded-lg border p-3 sm:grid-cols-2">
                    <Select
                      value={level.resolver_type}
                      onValueChange={(value) =>
                        setLevels((prev) =>
                          prev.map((l, i) => (i === index ? { ...l, resolver_type: value } : l))
                        )
                      }
                    >
                      <SelectTrigger>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {Object.entries(RESOLVER_TYPE_LABELS).map(([value, label]) => (
                          <SelectItem key={value} value={value}>
                            {label}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                    <Input
                      placeholder="Valor (ex.: diretor)"
                      value={level.resolver_value}
                      onChange={(e) =>
                        setLevels((prev) =>
                          prev.map((l, i) =>
                            i === index ? { ...l, resolver_value: e.target.value } : l
                          )
                        )
                      }
                    />
                    <Input
                      type="number"
                      placeholder="SLA (minutos)"
                      value={level.sla_minutes ?? ''}
                      onChange={(e) =>
                        setLevels((prev) =>
                          prev.map((l, i) =>
                            i === index
                              ? { ...l, sla_minutes: Number(e.target.value) || null }
                              : l
                          )
                        )
                      }
                    />
                  </div>
                ))}
              </div>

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
    </div>
  )
}
