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
import { Switch } from '@/components/ui/switch'
import { notify } from '@/lib/notify'
import { roleService, userService } from '@/services/resources'
import type { User } from '@/types/auth'
import { PERMISSIONS, ROLE_LABELS } from '@/types/auth'

const createSchema = z.object({
  email: z.string().email('E-mail inválido'),
  full_name: z.string().min(2, 'Obrigatório'),
  password: z.string().min(8, 'Mínimo 8 caracteres'),
  role_id: z.string().optional(),
})

const updateSchema = z.object({
  full_name: z.string().min(2, 'Obrigatório'),
  is_active: z.boolean(),
  role_id: z.string().optional(),
  password: z.string().optional(),
})

type CreateValues = z.infer<typeof createSchema>
type UpdateValues = z.infer<typeof updateSchema>

export function UsersPage() {
  const confirm = useConfirm()
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editing, setEditing] = useState<User | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['users', search],
    queryFn: () => userService.list({ search: search || undefined, limit: 100 }),
  })

  const { data: roles = [] } = useQuery({
    queryKey: ['roles'],
    queryFn: () => roleService.list(),
    retry: false,
  })

  const createForm = useForm<CreateValues>({
    resolver: zodResolver(createSchema),
    defaultValues: { email: '', full_name: '', password: '', role_id: '' },
  })

  const updateForm = useForm<UpdateValues>({
    resolver: zodResolver(updateSchema),
    defaultValues: { full_name: '', is_active: true, role_id: '', password: '' },
  })

  const saveMutation = useMutation({
    mutationFn: async (values: CreateValues | UpdateValues) => {
      if (editing) {
        const v = values as UpdateValues
        return userService.update(editing.id, {
          full_name: v.full_name,
          is_active: v.is_active,
          role_id: v.role_id || null,
          password: v.password || undefined,
        })
      }
      const v = values as CreateValues
      return userService.create({
        email: v.email,
        full_name: v.full_name,
        password: v.password,
        role_id: v.role_id || null,
      })
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['users'] })
      notify.success(editing ? 'Utilizador atualizado' : 'Utilizador criado')
      setDialogOpen(false)
      setEditing(null)
      createForm.reset()
      updateForm.reset()
    },
    onError: () => notify.error('Não foi possível guardar o utilizador'),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => userService.remove(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['users'] })
      notify.success('Utilizador eliminado')
    },
    onError: () => notify.error('Não foi possível eliminar o utilizador'),
  })

  const openCreate = () => {
    setEditing(null)
    createForm.reset()
    setDialogOpen(true)
  }

  const openEdit = (user: User) => {
    setEditing(user)
    updateForm.reset({
      full_name: user.full_name,
      is_active: user.is_active,
      role_id: user.role_id ?? '',
      password: '',
    })
    setDialogOpen(true)
  }

  const handleDelete = async (user: User) => {
    const ok = await confirm({
      title: 'Eliminar utilizador?',
      description: `${user.full_name} deixará de aceder ao sistema.`,
      destructive: true,
      confirmText: 'Eliminar',
    })
    if (ok) deleteMutation.mutate(user.id)
  }

  const columns: DataTableColumn<User>[] = useMemo(
    () => [
      { key: 'name', header: 'Nome', cell: (u) => <span className="font-medium">{u.full_name}</span> },
      { key: 'email', header: 'E-mail', cell: (u) => u.email },
      {
        key: 'role',
        header: 'Perfil',
        cell: (u) => (u.role ? ROLE_LABELS[u.role.code] ?? u.role.name : '—'),
      },
      {
        key: 'status',
        header: 'Estado',
        align: 'right',
        cell: (u) => (
          <Badge variant={u.is_active ? 'success' : 'secondary'}>
            {u.is_active ? 'Ativo' : 'Inativo'}
          </Badge>
        ),
      },
      {
        key: 'actions',
        header: '',
        align: 'right',
        cell: (u) => <RowActions onEdit={() => openEdit(u)} onDelete={() => handleDelete(u)} />,
      },
    ],
    []
  )

  return (
    <div className="space-y-6">
      <PageHeader
        title="Utilizadores"
        description="Gestão de contas e perfis de acesso."
        actions={
          <Can permission={PERMISSIONS.USERS_CREATE}>
            <Button size="sm" onClick={openCreate}>
              <Plus className="h-4 w-4" />
              Novo utilizador
            </Button>
          </Can>
        }
      />

      <SearchInput value={search} onChange={setSearch} placeholder="Pesquisar por nome ou e-mail..." />

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        loading={isLoading}
        getRowId={(u) => u.id}
        emptyTitle="Sem utilizadores"
        emptyDescription="Crie o primeiro utilizador do sistema."
      />

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{editing ? 'Editar utilizador' : 'Novo utilizador'}</DialogTitle>
          </DialogHeader>
          {editing ? (
            <Form {...updateForm}>
              <form onSubmit={updateForm.handleSubmit((v) => saveMutation.mutate(v))} className="space-y-4">
                <FormField control={updateForm.control} name="full_name" render={({ field }) => (
                  <FormItem><FormLabel>Nome</FormLabel><FormControl><Input {...field} /></FormControl><FormMessage /></FormItem>
                )} />
                <FormField control={updateForm.control} name="role_id" render={({ field }) => (
                  <FormItem>
                    <FormLabel>Perfil</FormLabel>
                    <Select value={field.value} onValueChange={field.onChange}>
                      <FormControl><SelectTrigger><SelectValue placeholder="Selecione" /></SelectTrigger></FormControl>
                      <SelectContent>
                        {roles.map((r) => (
                          <SelectItem key={r.id} value={r.id}>{r.name}</SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </FormItem>
                )} />
                <FormField control={updateForm.control} name="password" render={({ field }) => (
                  <FormItem><FormLabel>Nova palavra-passe</FormLabel><FormControl><Input type="password" placeholder="Opcional" {...field} /></FormControl></FormItem>
                )} />
                <FormField control={updateForm.control} name="is_active" render={({ field }) => (
                  <FormItem className="flex items-center justify-between rounded-lg border p-3">
                    <FormLabel>Conta ativa</FormLabel>
                    <FormControl><Switch checked={field.value} onCheckedChange={field.onChange} /></FormControl>
                  </FormItem>
                )} />
                <DialogFooter>
                  <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>Cancelar</Button>
                  <Button type="submit" loading={saveMutation.isPending}>Guardar</Button>
                </DialogFooter>
              </form>
            </Form>
          ) : (
            <Form {...createForm}>
              <form onSubmit={createForm.handleSubmit((v) => saveMutation.mutate(v))} className="space-y-4">
                <FormField control={createForm.control} name="full_name" render={({ field }) => (
                  <FormItem><FormLabel>Nome</FormLabel><FormControl><Input {...field} /></FormControl><FormMessage /></FormItem>
                )} />
                <FormField control={createForm.control} name="email" render={({ field }) => (
                  <FormItem><FormLabel>E-mail</FormLabel><FormControl><Input type="email" {...field} /></FormControl><FormMessage /></FormItem>
                )} />
                <FormField control={createForm.control} name="password" render={({ field }) => (
                  <FormItem><FormLabel>Palavra-passe</FormLabel><FormControl><Input type="password" {...field} /></FormControl><FormMessage /></FormItem>
                )} />
                <FormField control={createForm.control} name="role_id" render={({ field }) => (
                  <FormItem>
                    <FormLabel>Perfil</FormLabel>
                    <Select value={field.value} onValueChange={field.onChange}>
                      <FormControl><SelectTrigger><SelectValue placeholder="Selecione" /></SelectTrigger></FormControl>
                      <SelectContent>
                        {roles.map((r) => (
                          <SelectItem key={r.id} value={r.id}>{r.name}</SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </FormItem>
                )} />
                <DialogFooter>
                  <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>Cancelar</Button>
                  <Button type="submit" loading={saveMutation.isPending}>Criar</Button>
                </DialogFooter>
              </form>
            </Form>
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}
