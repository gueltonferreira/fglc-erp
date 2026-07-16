import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Plus } from 'lucide-react'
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
  type ApprovalPolicy,
  type PolicyStepInput,
} from '@/services/approvals'
import { APPROVAL_MODE_LABELS, RESOLVER_TYPE_LABELS } from '@/types/approvals'
import { PERMISSIONS } from '@/types/auth'

const stepSchema = z.object({
  step_order: z.coerce.number().min(1),
  name: z.string().min(1, 'Obrigatório'),
  resolver_type: z.string().min(1, 'Obrigatório'),
  resolver_value: z.string().min(1, 'Obrigatório'),
  required_approvals: z.coerce.number().min(1).optional(),
  sla_minutes: z.coerce.number().min(1).optional().nullable(),
})

const policySchema = z.object({
  code: z.string().min(2, 'Obrigatório'),
  name: z.string().min(2, 'Obrigatório'),
  description: z.string().optional(),
  operation_code: z.string().min(1, 'Seleccione uma operação'),
  mode: z.enum(['sequential', 'parallel']),
  priority: z.coerce.number().min(1).optional(),
  required_approvals: z.coerce.number().min(1).optional(),
  sla_minutes: z.coerce.number().min(1).optional().nullable(),
  escalation_path_id: z.string().optional(),
  auto_execute: z.boolean(),
  is_active: z.boolean(),
  steps: z.array(stepSchema).optional(),
})

type PolicyFormValues = z.infer<typeof policySchema>

const defaultStep = (): PolicyStepInput => ({
  step_order: 1,
  name: 'Aprovação',
  resolver_type: 'role',
  resolver_value: 'gerente',
  required_approvals: 1,
})

export function ApprovalPoliciesPage() {
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editing, setEditing] = useState<ApprovalPolicy | null>(null)
  const [steps, setSteps] = useState<PolicyStepInput[]>([defaultStep()])

  const { data: policies = [], isLoading } = useQuery({
    queryKey: ['approvals', 'policies'],
    queryFn: () => approvalsService.listPolicies(),
  })

  const { data: operations = [] } = useQuery({
    queryKey: ['approvals', 'operations'],
    queryFn: () => approvalsService.listOperations(),
  })

  const { data: escalationPaths = [] } = useQuery({
    queryKey: ['approvals', 'escalation-paths'],
    queryFn: () => approvalsService.listEscalationPaths(),
  })

  const form = useForm<PolicyFormValues>({
    resolver: zodResolver(policySchema),
    defaultValues: {
      code: '',
      name: '',
      description: '',
      operation_code: '',
      mode: 'sequential',
      priority: 100,
      required_approvals: 1,
      sla_minutes: null,
      escalation_path_id: '',
      auto_execute: true,
      is_active: true,
    },
  })

  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase()
    if (!term) return policies
    return policies.filter(
      (p) =>
        p.name.toLowerCase().includes(term) ||
        p.code.toLowerCase().includes(term) ||
        p.operation_code.toLowerCase().includes(term)
    )
  }, [policies, search])

  const saveMutation = useMutation({
    mutationFn: async (values: PolicyFormValues) => {
      const payload = {
        name: values.name,
        description: values.description || null,
        mode: values.mode,
        is_active: values.is_active,
        priority: values.priority,
        required_approvals: values.required_approvals,
        sla_minutes: values.sla_minutes || null,
        escalation_path_id: values.escalation_path_id || null,
        auto_execute: values.auto_execute,
        steps: steps.map((s, i) => ({ ...s, step_order: i + 1 })),
      }
      if (editing) {
        return approvalsService.updatePolicy(editing.id, payload)
      }
      return approvalsService.createPolicy({
        ...payload,
        code: values.code,
        operation_code: values.operation_code,
      })
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['approvals', 'policies'] })
      notify.success(editing ? 'Política actualizada' : 'Política criada')
      setDialogOpen(false)
      setEditing(null)
      form.reset()
      setSteps([defaultStep()])
    },
    onError: (err: { response?: { data?: { detail?: string } } }) => {
      notify.error(err.response?.data?.detail ?? 'Não foi possível guardar a política')
    },
  })

  const openCreate = () => {
    setEditing(null)
    form.reset()
    setSteps([defaultStep()])
    setDialogOpen(true)
  }

  const openEdit = (policy: ApprovalPolicy) => {
    setEditing(policy)
    form.reset({
      code: policy.code,
      name: policy.name,
      description: policy.description ?? '',
      operation_code: policy.operation_code,
      mode: policy.mode as 'sequential' | 'parallel',
      priority: policy.priority,
      required_approvals: policy.required_approvals,
      sla_minutes: policy.sla_minutes,
      escalation_path_id: policy.escalation_path_id ?? '',
      auto_execute: policy.auto_execute,
      is_active: policy.is_active,
    })
    setSteps(
      policy.steps.length > 0
        ? policy.steps.map((s) => ({
            step_order: s.step_order,
            name: s.name,
            resolver_type: s.resolver_type,
            resolver_value: s.resolver_value,
            parallel_group: s.parallel_group,
            required_approvals: s.required_approvals,
            sla_minutes: s.sla_minutes,
          }))
        : [defaultStep()]
    )
    setDialogOpen(true)
  }

  const columns: DataTableColumn<ApprovalPolicy>[] = [
    {
      key: 'code',
      header: 'Código',
      cell: (row) => (
        <div>
          <p className="font-medium">{row.code}</p>
          <p className="text-xs text-muted-foreground">{row.operation_code}</p>
        </div>
      ),
    },
    { key: 'name', header: 'Nome', cell: (row) => row.name },
    {
      key: 'mode',
      header: 'Modo',
      cell: (row) => APPROVAL_MODE_LABELS[row.mode as keyof typeof APPROVAL_MODE_LABELS] ?? row.mode,
    },
    {
      key: 'steps',
      header: 'Etapas',
      cell: (row) => row.steps.length,
    },
    {
      key: 'priority',
      header: 'Prioridade',
      cell: (row) => row.priority,
    },
    {
      key: 'status',
      header: 'Estado',
      cell: (row) => (
        <Badge variant={row.is_active ? 'default' : 'secondary'}>
          {row.is_active ? 'Activa' : 'Inactiva'}
        </Badge>
      ),
    },
    {
      key: 'actions',
      header: '',
      cell: (row) => (
        <Can permission={PERMISSIONS.APPROVALS_MANAGE}>
          <Button variant="ghost" size="sm" onClick={() => openEdit(row)}>
            Editar
          </Button>
        </Can>
      ),
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title="Políticas de Aprovação"
        description="Configure regras e etapas para cada operação."
        actions={
          <Can permission={PERMISSIONS.APPROVALS_MANAGE}>
            <Button onClick={openCreate}>
              <Plus className="mr-2 h-4 w-4" />
              Nova política
            </Button>
          </Can>
        }
      />

      <SearchInput value={search} onChange={setSearch} placeholder="Pesquisar políticas…" />

      <DataTable
        columns={columns}
        data={filtered}
        loading={isLoading}
        getRowId={(row) => row.id}
        emptyTitle="Nenhuma política configurada."
      />

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>{editing ? 'Editar política' : 'Nova política'}</DialogTitle>
          </DialogHeader>
          <Form {...form}>
            <form
              className="space-y-4"
              onSubmit={form.handleSubmit((values) => saveMutation.mutate(values))}
            >
              {!editing && (
                <>
                  <FormField
                    control={form.control}
                    name="code"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>Código</FormLabel>
                        <FormControl>
                          <Input {...field} placeholder="contract_cancel_manager" />
                        </FormControl>
                        <FormMessage />
                      </FormItem>
                    )}
                  />
                  <FormField
                    control={form.control}
                    name="operation_code"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>Operação</FormLabel>
                        <Select value={field.value} onValueChange={field.onChange}>
                          <FormControl>
                            <SelectTrigger>
                              <SelectValue placeholder="Seleccionar operação" />
                            </SelectTrigger>
                          </FormControl>
                          <SelectContent>
                            {operations.map((op) => (
                              <SelectItem key={op.id} value={op.code}>
                                {op.name} ({op.code})
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                        <FormMessage />
                      </FormItem>
                    )}
                  />
                </>
              )}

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

              <div className="grid gap-4 sm:grid-cols-2">
                <FormField
                  control={form.control}
                  name="mode"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>Modo</FormLabel>
                      <Select value={field.value} onValueChange={field.onChange}>
                        <FormControl>
                          <SelectTrigger>
                            <SelectValue />
                          </SelectTrigger>
                        </FormControl>
                        <SelectContent>
                          <SelectItem value="sequential">Sequencial</SelectItem>
                          <SelectItem value="parallel">Paralelo</SelectItem>
                        </SelectContent>
                      </Select>
                      <FormMessage />
                    </FormItem>
                  )}
                />
                <FormField
                  control={form.control}
                  name="priority"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>Prioridade</FormLabel>
                      <FormControl>
                        <Input type="number" {...field} />
                      </FormControl>
                      <FormMessage />
                    </FormItem>
                  )}
                />
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <FormField
                  control={form.control}
                  name="sla_minutes"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>SLA (minutos)</FormLabel>
                      <FormControl>
                        <Input
                          type="number"
                          value={field.value ?? ''}
                          onChange={(e) =>
                            field.onChange(e.target.value ? Number(e.target.value) : null)
                          }
                        />
                      </FormControl>
                      <FormMessage />
                    </FormItem>
                  )}
                />
                <FormField
                  control={form.control}
                  name="escalation_path_id"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>Path de escalada</FormLabel>
                      <Select value={field.value ?? ''} onValueChange={field.onChange}>
                        <FormControl>
                          <SelectTrigger>
                            <SelectValue placeholder="Nenhum" />
                          </SelectTrigger>
                        </FormControl>
                        <SelectContent>
                          <SelectItem value="">Nenhum</SelectItem>
                          {escalationPaths.map((path) => (
                            <SelectItem key={path.id} value={path.id}>
                              {path.name}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                      <FormMessage />
                    </FormItem>
                  )}
                />
              </div>

              <div className="flex flex-wrap gap-6">
                <FormField
                  control={form.control}
                  name="auto_execute"
                  render={({ field }) => (
                    <FormItem className="flex items-center gap-2 space-y-0">
                      <FormControl>
                        <Switch checked={field.value} onCheckedChange={field.onChange} />
                      </FormControl>
                      <FormLabel>Execução automática</FormLabel>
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
                      <FormLabel>Activa</FormLabel>
                    </FormItem>
                  )}
                />
              </div>

              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <FormLabel>Etapas</FormLabel>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      setSteps((prev) => [
                        ...prev,
                        { ...defaultStep(), step_order: prev.length + 1 },
                      ])
                    }
                  >
                    Adicionar etapa
                  </Button>
                </div>
                {steps.map((step, index) => (
                  <div key={index} className="grid gap-2 rounded-lg border p-3 sm:grid-cols-2">
                    <Input
                      placeholder="Nome da etapa"
                      value={step.name}
                      onChange={(e) =>
                        setSteps((prev) =>
                          prev.map((s, i) => (i === index ? { ...s, name: e.target.value } : s))
                        )
                      }
                    />
                    <Select
                      value={step.resolver_type}
                      onValueChange={(value) =>
                        setSteps((prev) =>
                          prev.map((s, i) =>
                            i === index ? { ...s, resolver_type: value } : s
                          )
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
                      placeholder="Valor (ex.: gerente)"
                      value={step.resolver_value}
                      onChange={(e) =>
                        setSteps((prev) =>
                          prev.map((s, i) =>
                            i === index ? { ...s, resolver_value: e.target.value } : s
                          )
                        )
                      }
                    />
                    <Input
                      type="number"
                      placeholder="Aprovações necessárias"
                      value={step.required_approvals ?? 1}
                      onChange={(e) =>
                        setSteps((prev) =>
                          prev.map((s, i) =>
                            i === index
                              ? { ...s, required_approvals: Number(e.target.value) || 1 }
                              : s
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
