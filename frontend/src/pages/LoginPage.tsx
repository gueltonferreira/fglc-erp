import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { useNavigate } from 'react-router-dom'
import { isAxiosError } from 'axios'
import { motion } from 'framer-motion'
import { AlertCircle, Building2, ShieldCheck, TrendingUp } from 'lucide-react'
import { useAuth } from '@/contexts/AuthContext'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Logo } from '@/components/common/Logo'
import { ThemeToggle } from '@/components/common/ThemeToggle'
import { notify } from '@/lib/notify'
import { loginSchema, type LoginFormData } from '@/schemas/loginSchema'

const highlights = [
  { icon: Building2, text: 'Empreendimentos, lotes e contratos num só lugar' },
  { icon: TrendingUp, text: 'Indicadores comerciais e financeiros em tempo real' },
  { icon: ShieldCheck, text: 'Perfis e permissões granulares por utilizador' },
]

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [error, setError] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormData>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: '', password: '' },
  })

  const onSubmit = async (data: LoginFormData) => {
    setError(null)
    try {
      await login(data)
      notify.success('Sessão iniciada', 'Bem-vindo ao FGLC ERP.')
      navigate('/dashboard')
    } catch (err) {
      if (isAxiosError(err) && err.response?.status === 401) {
        setError('E-mail ou palavra-passe inválidos.')
      } else {
        setError('Erro ao iniciar sessão. Tente novamente.')
      }
    }
  }

  return (
    <div className="flex min-h-screen bg-background">
      <div className="relative hidden flex-1 flex-col justify-between overflow-hidden bg-gradient-to-br from-brand-700 via-brand-800 to-brand-950 p-12 text-white lg:flex">
        <div className="absolute -right-24 -top-24 h-96 w-96 rounded-full bg-white/10 blur-3xl" />
        <div className="absolute -bottom-32 -left-16 h-96 w-96 rounded-full bg-brand-400/20 blur-3xl" />

        <Logo size="md" showText={false} className="relative" />

        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="relative max-w-md space-y-6"
        >
          <h1 className="text-4xl font-bold leading-tight">Gestão imobiliária inteligente</h1>
          <p className="text-lg text-brand-100">
            Plataforma integrada para empreendimentos, clientes, contratos e finanças.
          </p>
          <ul className="space-y-3">
            {highlights.map((item) => (
              <li key={item.text} className="flex items-center gap-3 text-brand-50">
                <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-white/15">
                  <item.icon className="h-5 w-5" />
                </span>
                <span className="text-sm">{item.text}</span>
              </li>
            ))}
          </ul>
        </motion.div>

        <p className="relative text-sm text-brand-200">
          &copy; {new Date().getFullYear()} FGLC ERP. Todos os direitos reservados.
        </p>
      </div>

      <div className="flex flex-1 items-center justify-center p-6 sm:p-8">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35 }}
          className="w-full max-w-md"
        >
          <div className="mb-8 flex items-center justify-between">
            <Logo size="sm" className="lg:hidden" />
            <div className="ml-auto">
              <ThemeToggle />
            </div>
          </div>

          <div className="rounded-2xl border bg-card p-8 shadow-sm">
            <div className="mb-8">
              <h2 className="text-2xl font-bold text-foreground">Entrar</h2>
              <p className="mt-1 text-sm text-muted-foreground">Aceda à sua conta para continuar.</p>
            </div>

            {error && (
              <div className="mb-6 flex items-center gap-2 rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">
                <AlertCircle className="h-4 w-4 shrink-0" />
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit(onSubmit)} className="space-y-5">
              <div className="space-y-2">
                <Label htmlFor="email">E-mail</Label>
                <Input
                  id="email"
                  type="email"
                  placeholder="seu@email.com"
                  autoComplete="email"
                  error={errors.email?.message}
                  {...register('email')}
                />
                {errors.email?.message && (
                  <p className="text-xs text-destructive">{errors.email.message}</p>
                )}
              </div>

              <div className="space-y-2">
                <Label htmlFor="password">Palavra-passe</Label>
                <Input
                  id="password"
                  type="password"
                  placeholder="••••••••"
                  autoComplete="current-password"
                  error={errors.password?.message}
                  {...register('password')}
                />
                {errors.password?.message && (
                  <p className="text-xs text-destructive">{errors.password.message}</p>
                )}
              </div>

              <Button type="submit" className="w-full" loading={isSubmitting}>
                Entrar
              </Button>
            </form>

            <p className="mt-6 text-center text-xs text-muted-foreground">Utilizadores de demonstração</p>
            <div className="mt-3 space-y-1.5 rounded-lg bg-muted/60 p-4 text-xs text-muted-foreground">
              <p><strong className="text-foreground">Administrador:</strong> admin@fglc.com / Admin@123</p>
              <p><strong className="text-foreground">Gerente:</strong> gerente@fglc.com / Gerente@123</p>
              <p><strong className="text-foreground">Comercial:</strong> comercial@fglc.com / Comercial@123</p>
              <p><strong className="text-foreground">Caixa:</strong> caixa@fglc.com / Caixa@123</p>
            </div>
          </div>
        </motion.div>
      </div>
    </div>
  )
}
