import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { useNavigate } from 'react-router-dom'
import { isAxiosError } from 'axios'
import { motion } from 'framer-motion'
import { AlertCircle, KeyRound, ShieldCheck } from 'lucide-react'
import { useAuth } from '@/contexts/AuthContext'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Logo } from '@/components/common/Logo'
import { ThemeToggle } from '@/components/common/ThemeToggle'
import { notify } from '@/lib/notify'
import { authService } from '@/services/auth'
import { changePasswordSchema, type ChangePasswordFormData } from '@/schemas/passwordSchema'

export function ChangePasswordPage() {
  const navigate = useNavigate()
  const { refreshUser, logout, mustChangePassword } = useAuth()
  const [error, setError] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ChangePasswordFormData>({
    resolver: zodResolver(changePasswordSchema),
    defaultValues: { current_password: '', new_password: '', confirm_password: '' },
  })

  const onSubmit = async (data: ChangePasswordFormData) => {
    setError(null)
    try {
      await authService.changePassword({
        current_password: data.current_password,
        new_password: data.new_password,
      })
      await refreshUser()
      notify.success('Palavra-passe actualizada', 'Já pode continuar a utilizar o sistema.')
      navigate('/dashboard')
    } catch (err) {
      if (isAxiosError(err)) {
        if (err.response?.status === 401) {
          setError('Palavra-passe actual incorrecta.')
        } else if (err.response?.status === 422) {
          setError(String(err.response.data?.detail ?? 'Palavra-passe inválida.'))
        } else {
          setError('Não foi possível actualizar a palavra-passe.')
        }
      } else {
        setError('Não foi possível actualizar a palavra-passe.')
      }
    }
  }

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-background p-6">
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35 }}
        className="w-full max-w-md"
      >
        <div className="mb-8 flex items-center justify-between">
          <Logo size="sm" />
          <ThemeToggle />
        </div>

        <div className="rounded-2xl border bg-card p-8 shadow-sm">
          <div className="mb-6 flex items-start gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand-50 text-brand-700 dark:bg-brand-950 dark:text-brand-300">
              <KeyRound className="h-5 w-5" />
            </span>
            <div>
              <h2 className="text-2xl font-bold text-foreground">Alterar palavra-passe</h2>
              <p className="mt-1 text-sm text-muted-foreground">
                {mustChangePassword
                  ? 'Por segurança, deve definir uma nova palavra-passe antes de continuar.'
                  : 'Actualize a sua palavra-passe de acesso.'}
              </p>
            </div>
          </div>

          {mustChangePassword && (
            <div className="mb-6 flex items-center gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-800 dark:text-amber-200">
              <ShieldCheck className="h-4 w-4 shrink-0" />
              Alteração obrigatória no primeiro acesso.
            </div>
          )}

          {error && (
            <div className="mb-6 flex items-center gap-2 rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">
              <AlertCircle className="h-4 w-4 shrink-0" />
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-5">
            <div className="space-y-2">
              <Label htmlFor="current_password">Palavra-passe actual</Label>
              <Input
                id="current_password"
                type="password"
                autoComplete="current-password"
                {...register('current_password')}
              />
              {errors.current_password?.message && (
                <p className="text-xs text-destructive">{errors.current_password.message}</p>
              )}
            </div>

            <div className="space-y-2">
              <Label htmlFor="new_password">Nova palavra-passe</Label>
              <Input
                id="new_password"
                type="password"
                autoComplete="new-password"
                {...register('new_password')}
              />
              {errors.new_password?.message && (
                <p className="text-xs text-destructive">{errors.new_password.message}</p>
              )}
            </div>

            <div className="space-y-2">
              <Label htmlFor="confirm_password">Confirmar nova palavra-passe</Label>
              <Input
                id="confirm_password"
                type="password"
                autoComplete="new-password"
                {...register('confirm_password')}
              />
              {errors.confirm_password?.message && (
                <p className="text-xs text-destructive">{errors.confirm_password.message}</p>
              )}
            </div>

            <Button type="submit" className="w-full" loading={isSubmitting}>
              Guardar nova palavra-passe
            </Button>
          </form>

          {mustChangePassword && (
            <Button variant="ghost" className="mt-4 w-full" onClick={handleLogout}>
              Terminar sessão
            </Button>
          )}
        </div>
      </motion.div>
    </div>
  )
}
