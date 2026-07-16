import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { KeyRound, Pencil, Plus, Shield, Trash2 } from 'lucide-react'
import { DataTable, type DataTableColumn } from '@/components/common/DataTable'
import { PageHeader } from '@/components/common/PageHeader'
import { SearchInput } from '@/components/crud/SearchInput'
import { Can } from '@/components/auth/Can'
import { useConfirm } from '@/components/providers/ConfirmProvider'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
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
import { Switch } from '@/components/ui/switch'
import { notify } from '@/lib/notify'
import { roleService } from '@/services/resources'
import type { Permission, Role, RoleDetail } from '@/types/auth'
import { PERMISSIONS } from '@/types/auth'

const createSchema = z.object({
  code: z
    .string()
    .min(2, 'Obrigatório')
    .regex(/^[a-z][a-z0-9_]*$/, 'Use apenas minúsculas, números e underscore'),
  name: z.string().min(2, 'Obrigatório'),
  description: z.string().optional(),
})

const updateSchema = z.object({
  name: z.string().min(2, 'Obrigatório'),
  description: z.string().optional(),
  is_active: z.boolean(),
})

type CreateValues = z.infer<typeof createSchema>
type UpdateValues = z.infer<typeof updateSchema>

function groupPermissions(catalog: Permission[]) {
  const groups = new Map<string, Permission[]>()
  for (const permission of catalog) {
    const list = groups.get(permission.module) ?? []
    list.push(permission)
    groups.set(permission.module, list)
  }
  return Array.from(groups.entries()).sort(([a], [b]) => a.localeCompare(b))
}

export function RolesPage() {
  const confirm = useConfirm()
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [dialogOpen, setDialogOpen] = useState(false)
  const [permissionsOpen, setPermissionsOpen] = useState(false)
  const [editing, setEditing] = useState<Role | null>(null)
  const [permissionsRole, setPermissionsRole] = useState<RoleDetail | null>(null)
  const [selectedPermissions, setSelectedPermissions] = useState<Set<string>>(new Set())

  const { data: roles = [], isLoading } = useQuery({
    queryKey: ['roles'],
    queryFn: () => roleService.list(),
  })

  const { data: catalog = [] } = useQuery({
    queryKey: ['permissions-catalog'],
    queryFn: () => roleService.permissionsCatalog(),
    enabled: permissionsOpen,
  })

  const createForm = useForm<CreateValues>({
    resolver: zodResolver(createSchema),
    defaultValues: { code: '', name: '', description: '' },
  })

  const updateForm = useForm<UpdateValues>({
    resolver: zodResolver(updateSchema),
    defaultValues: { name: '', description: '', is_active: true },
  })

  const filteredRoles = useMemo(() => {
    const term = search.trim().toLowerCase()
    if (!term) return roles
    return roles.filter(
      (role) =>
        role.name.toLowerCase().includes(term) ||
        role.code.toLowerCase().includes(term) ||
        (role.description ?? '').toLowerCase().includes(term)
    )
  }, [roles, search])

  const saveMutation = useMutation({
    mutationFn: async (values: CreateValues | UpdateValues) => {
      if (editing) {
        const v = values as UpdateValues
        return roleService.update(editing.code, {
          name: v.name,
          description: v.description || null,
          is_active: v.is_active,
        })
      }
      const v = values as CreateValues
      return roleService.create({
        code: v.code,
        name: v.name,
        description: v.description || null,
      })
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['roles'] })
      notify.success(editing ? 'Perfil actualizado' : 'Perfil criado')
      setDialogOpen(false)
      setEditing(null)
      createForm.reset()
      updateForm.reset()
    },
    onError: () => notify.error('Não foi possível guardar o perfil'),
  })

  const deleteMutation = useMutation({
    mutationFn: (code: string) => roleService.remove(code),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['roles'] })
      notify.success('Perfil eliminado')
    },
    onError: () => notify.error('Não foi possível eliminar o perfil'),
  })

  const permissionsMutation = useMutation({
    mutationFn: ({ code, permission_codes }: { code: string; permission_codes: string[] }) =>
      roleService.setPermissions(code, permission_codes),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['roles'] })
      notify.success('Permissões actualizadas')
      setPermissionsOpen(false)
      setPermissionsRole(null)
    },
    onError: () => notify.error('Não foi possível actualizar permissões'),
  })

  const openCreate = () => {
    setEditing(null)
    createForm.reset()
    setDialogOpen(true)
  }

  const openEdit = (role: Role) => {
    setEditing(role)
    updateForm.reset({
      name: role.name,
      description: role.description ?? '',
      is_active: role.is_active,
    })
    setDialogOpen(true)
  }

  const openPermissions = async (role: Role) => {
    if (role.is_system) {
      notify.info('Perfil de sistema', 'As permissões de perfis de sistema são geridas pelo catálogo oficial.')
      return
    }
    const detail = await roleService.get(role.code)
    setPermissionsRole(detail)
    setSelectedPermissions(new Set(detail.permissions.map((p) => p.code)))
    setPermissionsOpen(true)
  }

  const handleDelete = async (role: Role) => {
    if (role.is_system) {
      notify.error('Perfis de sistema não podem ser eliminados')
      return
    }
    const ok = await confirm({
      title: 'Eliminar perfil?',
      description: `${role.name} deixará de estar disponível para atribuição.`,
      destructive: true,
      confirmText: 'Eliminar',
    })
    if (ok) deleteMutation.mutate(role.code)
  }

  const togglePermission = (code: string, checked: boolean) => {
    setSelectedPermissions((prev) => {
      const next = new Set(prev)
      if (checked) next.add(code)
      else next.delete(code)
      return next
    })
  }

  const toggleModule = (modulePermissions: Permission[], checked: boolean) => {
    setSelectedPermissions((prev) => {
      const next = new Set(prev)
      for (const permission of modulePermissions) {
        if (checked) next.add(permission.code)
        else next.delete(permission.code)
      }
      return next
    })
  }

  const columns: DataTableColumn<Role>[] = useMemo(
    () => [
      {
        key: 'name',
        header: 'Perfil',
        cell: (role) => (
          <div>
            <p className="font-medium">{role.name}</p>
            <p className="text-xs text-muted-foreground">{role.code}</p>
          </div>
        ),
      },
      {
        key: 'type',
        header: 'Tipo',
        cell: (role) =>
          role.is_system ? (
            <Badge variant="secondary">
              <Shield className="mr-1 h-3 w-3" />
              Sistema
            </Badge>
          ) : (
            <Badge variant="outline">Personalizado</Badge>
          ),
      },
      {
        key: 'status',
        header: 'Estado',
        align: 'right',
        cell: (role) => (
          <Badge variant={role.is_active ? 'success' : 'secondary'}>
            {role.is_active ? 'Ativo' : 'Inativo'}
          </Badge>
        ),
      },
      {
        key: 'actions',
        header: '',
        align: 'right',
        cell: (role) => (
          <div className="flex justify-end gap-1">
            <Can permission={PERMISSIONS.ROLES_MANAGE}>
              <Button
                variant="ghost"
                size="icon"
                onClick={() => void openPermissions(role)}
                aria-label="Permissões"
              >
                <KeyRound className="h-4 w-4" />
              </Button>
              <Button variant="ghost" size="icon" onClick={() => openEdit(role)} aria-label="Editar">
                <Pencil className="h-4 w-4" />
              </Button>
              {!role.is_system && (
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={() => void handleDelete(role)}
                  aria-label="Eliminar"
                >
                  <Trash2 className="h-4 w-4 text-destructive" />
                </Button>
              )}
            </Can>
          </div>
        ),
      },
    ],
    []
  )

  return (
    <div className="space-y-6">
      <PageHeader
        title="Perfis e permissões"
        description="Gestão de perfis de acesso e permissões por módulo."
        actions={
          <Can permission={PERMISSIONS.ROLES_MANAGE}>
            <Button size="sm" onClick={openCreate}>
              <Plus className="h-4 w-4" />
              Novo perfil
            </Button>
          </Can>
        }
      />

      <SearchInput value={search} onChange={setSearch} placeholder="Pesquisar perfis..." />

      <DataTable
        columns={columns}
        data={filteredRoles}
        loading={isLoading}
        getRowId={(role) => role.id}
        emptyTitle="Sem perfis"
        emptyDescription="Crie um perfil personalizado para atribuir permissões específicas."
      />

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{editing ? 'Editar perfil' : 'Novo perfil'}</DialogTitle>
          </DialogHeader>
          {editing ? (
            <Form {...updateForm}>
              <form onSubmit={updateForm.handleSubmit((v) => saveMutation.mutate(v))} className="space-y-4">
                <FormField
                  control={updateForm.control}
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
                  control={updateForm.control}
                  name="description"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>Descrição</FormLabel>
                      <FormControl>
                        <Textarea rows={3} {...field} />
                      </FormControl>
                    </FormItem>
                  )}
                />
                {!editing.is_system && (
                  <FormField
                    control={updateForm.control}
                    name="is_active"
                    render={({ field }) => (
                      <FormItem className="flex items-center justify-between rounded-lg border p-3">
                        <FormLabel>Perfil activo</FormLabel>
                        <FormControl>
                          <Switch checked={field.value} onCheckedChange={field.onChange} />
                        </FormControl>
                      </FormItem>
                    )}
                  />
                )}
                <DialogFooter>
                  <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>
                    Cancelar
                  </Button>
                  <Button type="submit" loading={saveMutation.isPending}>
                    Guardar
                  </Button>
                </DialogFooter>
              </form>
            </Form>
          ) : (
            <Form {...createForm}>
              <form onSubmit={createForm.handleSubmit((v) => saveMutation.mutate(v))} className="space-y-4">
                <FormField
                  control={createForm.control}
                  name="code"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>Código</FormLabel>
                      <FormControl>
                        <Input placeholder="ex.: auditor_interno" {...field} />
                      </FormControl>
                      <FormMessage />
                    </FormItem>
                  )}
                />
                <FormField
                  control={createForm.control}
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
                  control={createForm.control}
                  name="description"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>Descrição</FormLabel>
                      <FormControl>
                        <Textarea rows={3} {...field} />
                      </FormControl>
                    </FormItem>
                  )}
                />
                <DialogFooter>
                  <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>
                    Cancelar
                  </Button>
                  <Button type="submit" loading={saveMutation.isPending}>
                    Criar
                  </Button>
                </DialogFooter>
              </form>
            </Form>
          )}
        </DialogContent>
      </Dialog>

      <Dialog open={permissionsOpen} onOpenChange={setPermissionsOpen}>
        <DialogContent className="max-h-[85vh] max-w-2xl overflow-y-auto">
          <DialogHeader>
            <DialogTitle>Permissões — {permissionsRole?.name}</DialogTitle>
          </DialogHeader>
          <div className="space-y-6">
            {groupPermissions(catalog).map(([module, modulePermissions]) => {
              const allSelected = modulePermissions.every((p) => selectedPermissions.has(p.code))
              const someSelected = modulePermissions.some((p) => selectedPermissions.has(p.code))
              return (
                <div key={module} className="space-y-3">
                  <div className="flex items-center gap-2">
                    <Checkbox
                      checked={allSelected ? true : someSelected ? 'indeterminate' : false}
                      onCheckedChange={(checked) =>
                        toggleModule(modulePermissions, checked === true)
                      }
                    />
                    <p className="font-medium capitalize">{module.replace(/_/g, ' ')}</p>
                  </div>
                  <div className="ml-6 grid gap-2 sm:grid-cols-2">
                    {modulePermissions.map((permission) => (
                      <label
                        key={permission.id}
                        className="flex cursor-pointer items-start gap-2 rounded-md border p-2 text-sm"
                      >
                        <Checkbox
                          checked={selectedPermissions.has(permission.code)}
                          onCheckedChange={(checked) =>
                            togglePermission(permission.code, checked === true)
                          }
                        />
                        <span>
                          <span className="font-medium">{permission.name}</span>
                          <span className="block text-xs text-muted-foreground">{permission.code}</span>
                        </span>
                      </label>
                    ))}
                  </div>
                </div>
              )
            })}
          </div>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => setPermissionsOpen(false)}>
              Cancelar
            </Button>
            <Button
              loading={permissionsMutation.isPending}
              onClick={() => {
                if (!permissionsRole) return
                permissionsMutation.mutate({
                  code: permissionsRole.code,
                  permission_codes: Array.from(selectedPermissions),
                })
              }}
            >
              Guardar permissões
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
