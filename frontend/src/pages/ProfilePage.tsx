import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { useNavigate } from 'react-router-dom'
import { PageHeader } from '@/components/common/PageHeader'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from '@/components/ui/form'
import { Input } from '@/components/ui/input'
import { useAuth } from '@/contexts/AuthContext'
import { formatDateTime } from '@/lib/locale'
import { notify } from '@/lib/notify'
import { authService } from '@/services/auth'
import { ROLE_LABELS } from '@/types/auth'

const profileSchema = z.object({
  full_name: z.string().min(2, 'Obrigatório'),
  phone: z.string().optional(),
  department: z.string().optional(),
  position: z.string().optional(),
})

type ProfileValues = z.infer<typeof profileSchema>

export function ProfilePage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { user, refreshUser } = useAuth()

  const form = useForm<ProfileValues>({
    resolver: zodResolver(profileSchema),
    values: {
      full_name: user?.full_name ?? '',
      phone: user?.phone ?? '',
      department: user?.department ?? '',
      position: user?.position ?? '',
    },
  })

  const saveMutation = useMutation({
    mutationFn: (values: ProfileValues) =>
      authService.updateProfile({
        full_name: values.full_name,
        phone: values.phone || null,
        department: values.department || null,
        position: values.position || null,
      }),
    onSuccess: async () => {
      await refreshUser()
      queryClient.invalidateQueries({ queryKey: ['users'] })
      notify.success('Perfil actualizado')
    },
    onError: () => notify.error('Não foi possível actualizar o perfil'),
  })

  if (!user) return null

  const roleLabel = user.role ? ROLE_LABELS[user.role.code] ?? user.role.name : '—'

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <PageHeader
        title="Meu perfil"
        description="Dados pessoais e informação de acesso."
        actions={
          <Button variant="outline" size="sm" onClick={() => navigate('/change-password')}>
            Alterar palavra-passe
          </Button>
        }
      />

      <div className="rounded-xl border bg-card p-6">
        <div className="mb-6 grid gap-4 sm:grid-cols-2">
          <div>
            <p className="text-xs text-muted-foreground">E-mail</p>
            <p className="font-medium">{user.email}</p>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Perfil</p>
            <p className="font-medium">{roleLabel}</p>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Estado</p>
            <Badge variant={user.is_active ? 'success' : 'secondary'}>
              {user.is_active ? 'Ativo' : 'Inativo'}
            </Badge>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Último acesso</p>
            <p className="font-medium">
              {user.last_login_at ? formatDateTime(user.last_login_at) : '—'}
            </p>
          </div>
        </div>

        <Form {...form}>
          <form onSubmit={form.handleSubmit((v) => saveMutation.mutate(v))} className="space-y-4">
            <FormField
              control={form.control}
              name="full_name"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Nome completo</FormLabel>
                  <FormControl>
                    <Input {...field} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
            <FormField
              control={form.control}
              name="phone"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Telefone</FormLabel>
                  <FormControl>
                    <Input {...field} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
            <FormField
              control={form.control}
              name="department"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Departamento</FormLabel>
                  <FormControl>
                    <Input {...field} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
            <FormField
              control={form.control}
              name="position"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Cargo</FormLabel>
                  <FormControl>
                    <Input {...field} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
            <div className="flex justify-end">
              <Button type="submit" loading={saveMutation.isPending}>
                Guardar alterações
              </Button>
            </div>
          </form>
        </Form>
      </div>
    </div>
  )
}
