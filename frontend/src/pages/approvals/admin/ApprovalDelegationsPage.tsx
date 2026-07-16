import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Plus } from 'lucide-react'
import { Can } from '@/components/auth/Can'
import { DataTable, type DataTableColumn } from '@/components/common/DataTable'
import { PageHeader } from '@/components/common/PageHeader'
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
import { Textarea } from '@/components/ui/textarea'
import { formatDateTime } from '@/lib/locale'
import { notify } from '@/lib/notify'
import { approvalsService, type ApprovalDelegation } from '@/services/approvals'
import { userService } from '@/services/resources'
import { PERMISSIONS } from '@/types/auth'

const createSchema = z
  .object({
    from_user_id: z.string().min(1, 'Seleccione o delegante'),
    to_user_id: z.string().min(1, 'Seleccione o delegado'),
    starts_at: z.string().min(1, 'Obrigatório'),
    ends_at: z.string().min(1, 'Obrigatório'),
    reason: z.string().optional(),
  })
  .refine((data) => data.from_user_id !== data.to_user_id, {
    message: 'Delegante e delegado devem ser diferentes',
    path: ['to_user_id'],
  })

type CreateValues = z.infer<typeof createSchema>

export function ApprovalDelegationsPage() {
  const confirm = useConfirm()
  const queryClient = useQueryClient()
  const [dialogOpen, setDialogOpen] = useState(false)

  const { data: delegations = [], isLoading } = useQuery({
    queryKey: ['approvals', 'delegations'],
    queryFn: () => approvalsService.listDelegations(),
  })

  const { data: usersData } = useQuery({
    queryKey: ['users', 'delegations'],
    queryFn: () => userService.list({ limit: 200 }),
  })

  const users = usersData?.items ?? []

  const form = useForm<CreateValues>({
    resolver: zodResolver(createSchema),
    defaultValues: {
      from_user_id: '',
      to_user_id: '',
      starts_at: '',
      ends_at: '',
      reason: '',
    },
  })

  const createMutation = useMutation({
    mutationFn: (values: CreateValues) =>
      approvalsService.createDelegation({
        from_user_id: values.from_user_id,
        to_user_id: values.to_user_id,
        starts_at: new Date(values.starts_at).toISOString(),
        ends_at: new Date(values.ends_at).toISOString(),
        reason: values.reason || null,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['approvals', 'delegations'] })
      notify.success('Delegação criada')
      setDialogOpen(false)
      form.reset()
    },
    onError: (err: { response?: { data?: { detail?: string } } }) => {
      notify.error(err.response?.data?.detail ?? 'Não foi possível criar a delegação')
    },
  })

  const deactivateMutation = useMutation({
    mutationFn: (id: string) => approvalsService.deactivateDelegation(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['approvals', 'delegations'] })
      notify.success('Delegação desactivada')
    },
    onError: () => notify.error('Não foi possível desactivar a delegação'),
  })

  const handleDeactivate = async (row: ApprovalDelegation) => {
    const ok = await confirm({
      title: 'Desactivar delegação?',
      description: `Delegação de ${row.from_user_name} para ${row.to_user_name} será desactivada.`,
      destructive: true,
      confirmText: 'Desactivar',
    })
    if (ok) deactivateMutation.mutate(row.id)
  }

  const columns: DataTableColumn<ApprovalDelegation>[] = [
    {
      key: 'from',
      header: 'Delegante',
      cell: (row) => row.from_user_name ?? row.from_user_id,
    },
    {
      key: 'to',
      header: 'Delegado',
      cell: (row) => row.to_user_name ?? row.to_user_id,
    },
    {
      key: 'period',
      header: 'Período',
      cell: (row) => (
        <div className="text-sm">
          <p>{formatDateTime(row.starts_at)}</p>
          <p className="text-muted-foreground">até {formatDateTime(row.ends_at)}</p>
        </div>
      ),
    },
    {
      key: 'reason',
      header: 'Motivo',
      cell: (row) => row.reason ?? '—',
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
      cell: (row) =>
        row.is_active ? (
          <Can permission={PERMISSIONS.APPROVALS_MANAGE}>
            <Button variant="ghost" size="sm" onClick={() => handleDeactivate(row)}>
              Desactivar
            </Button>
          </Can>
        ) : null,
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title="Delegações"
        description="Permita que um utilizador aprove em nome de outro durante um período."
        actions={
          <Can permission={PERMISSIONS.APPROVALS_MANAGE}>
            <Button onClick={() => setDialogOpen(true)}>
              <Plus className="mr-2 h-4 w-4" />
              Nova delegação
            </Button>
          </Can>
        }
      />

      <DataTable
        columns={columns}
        data={delegations}
        loading={isLoading}
        getRowId={(row) => row.id}
        emptyTitle="Nenhuma delegação activa."
      />

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>Nova delegação</DialogTitle>
          </DialogHeader>
          <Form {...form}>
            <form
              className="space-y-4"
              onSubmit={form.handleSubmit((values) => createMutation.mutate(values))}
            >
              <FormField
                control={form.control}
                name="from_user_id"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Delegante</FormLabel>
                    <Select value={field.value} onValueChange={field.onChange}>
                      <FormControl>
                        <SelectTrigger>
                          <SelectValue placeholder="Seleccionar utilizador" />
                        </SelectTrigger>
                      </FormControl>
                      <SelectContent>
                        {users.map((user) => (
                          <SelectItem key={user.id} value={user.id}>
                            {user.full_name}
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
                name="to_user_id"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Delegado</FormLabel>
                    <Select value={field.value} onValueChange={field.onChange}>
                      <FormControl>
                        <SelectTrigger>
                          <SelectValue placeholder="Seleccionar utilizador" />
                        </SelectTrigger>
                      </FormControl>
                      <SelectContent>
                        {users.map((user) => (
                          <SelectItem key={user.id} value={user.id}>
                            {user.full_name}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <div className="grid gap-4 sm:grid-cols-2">
                <FormField
                  control={form.control}
                  name="starts_at"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>Início</FormLabel>
                      <FormControl>
                        <Input type="datetime-local" {...field} />
                      </FormControl>
                      <FormMessage />
                    </FormItem>
                  )}
                />
                <FormField
                  control={form.control}
                  name="ends_at"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>Fim</FormLabel>
                      <FormControl>
                        <Input type="datetime-local" {...field} />
                      </FormControl>
                      <FormMessage />
                    </FormItem>
                  )}
                />
              </div>
              <FormField
                control={form.control}
                name="reason"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Motivo</FormLabel>
                    <FormControl>
                      <Textarea {...field} rows={2} placeholder="Opcional" />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <DialogFooter>
                <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>
                  Cancelar
                </Button>
                <Button type="submit" disabled={createMutation.isPending}>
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
