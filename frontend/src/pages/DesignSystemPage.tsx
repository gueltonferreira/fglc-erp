import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Palette, Save } from 'lucide-react'
import { PageHeader } from '@/components/common/PageHeader'
import { DataTable, type DataTableColumn } from '@/components/common/DataTable'
import { useConfirm } from '@/components/providers/ConfirmProvider'
import { notify } from '@/lib/notify'
import { formatCurrency } from '@/lib/utils'
import { Typography } from '@/components/ui/typography'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Checkbox } from '@/components/ui/checkbox'
import { Switch } from '@/components/ui/switch'
import { Separator } from '@/components/ui/separator'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import {
  Form,
  FormControl,
  FormDescription,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from '@/components/ui/form'

const colorTokens = [
  { name: 'primary', className: 'bg-primary' },
  { name: 'secondary', className: 'bg-secondary' },
  { name: 'accent', className: 'bg-accent' },
  { name: 'muted', className: 'bg-muted' },
  { name: 'success', className: 'bg-success' },
  { name: 'warning', className: 'bg-warning' },
  { name: 'destructive', className: 'bg-destructive' },
  { name: 'border', className: 'bg-border' },
]

const typographyVariants = ['display', 'h1', 'h2', 'h3', 'h4', 'lead', 'p', 'muted', 'caption'] as const

interface DemoRow {
  id: string
  client: string
  development: string
  amount: number
  status: 'Concluído' | 'Pendente'
}

const demoRows: DemoRow[] = [
  { id: '1', client: 'Maria da Conceição', development: 'Vila Cumbula', amount: 2_500_000, status: 'Concluído' },
  { id: '2', client: 'João Alberto', development: 'Talatona', amount: 1_200_000, status: 'Pendente' },
  { id: '3', client: 'Ana Bumba', development: 'Kilamba', amount: 3_100_000, status: 'Concluído' },
]

const demoColumns: DataTableColumn<DemoRow>[] = [
  { key: 'client', header: 'Cliente', cell: (r) => <span className="font-medium">{r.client}</span> },
  { key: 'development', header: 'Empreendimento', cell: (r) => r.development },
  { key: 'amount', header: 'Valor', align: 'right', cell: (r) => formatCurrency(r.amount) },
  {
    key: 'status',
    header: 'Estado',
    align: 'right',
    cell: (r) => (
      <Badge variant={r.status === 'Concluído' ? 'success' : 'warning'}>{r.status}</Badge>
    ),
  },
]

const formSchema = z.object({
  full_name: z.string().min(2, 'Introduza pelo menos 2 caracteres.'),
  development: z.string().min(1, 'Selecione um empreendimento.'),
  notes: z.string().optional(),
  active: z.boolean(),
  terms: z.boolean().refine((value) => value, 'É necessário aceitar para continuar.'),
})

type FormValues = z.infer<typeof formSchema>

export function DesignSystemPage() {
  const confirm = useConfirm()
  const form = useForm<FormValues>({
    resolver: zodResolver(formSchema),
    defaultValues: { full_name: '', development: '', notes: '', active: true, terms: false },
  })

  const onSubmit = (values: FormValues) => {
    notify.success('Formulário válido', `${values.full_name} · ${values.development}`)
  }

  const handleConfirm = async () => {
    const ok = await confirm({
      title: 'Eliminar exemplo?',
      description: 'Demonstração do diálogo de confirmação assíncrono.',
      destructive: true,
      confirmText: 'Eliminar',
    })
    if (ok) notify.success('Confirmado')
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Design System"
        description="Referência viva dos componentes, tokens e padrões do FGLC ERP."
        actions={
          <Badge variant="secondary" className="gap-1">
            <Palette className="h-3.5 w-3.5" /> shadcn/ui
          </Badge>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle>Cores institucionais</CardTitle>
          <CardDescription>Tokens semânticos — claros e escuros automaticamente.</CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-8">
          {colorTokens.map((token) => (
            <div key={token.name} className="space-y-1.5">
              <div className={`h-14 w-full rounded-lg border ${token.className}`} />
              <p className="text-xs font-medium text-muted-foreground">{token.name}</p>
            </div>
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Tipografia</CardTitle>
          <CardDescription>Escala baseada em Inter.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {typographyVariants.map((variant) => (
            <div key={variant} className="flex items-baseline gap-4">
              <span className="w-20 shrink-0 text-xs text-muted-foreground">{variant}</span>
              <Typography variant={variant}>Empreendimento Vila Cumbula</Typography>
            </div>
          ))}
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Botões</CardTitle>
            <CardDescription>Variantes e tamanhos.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-3">
            <Button>Primário</Button>
            <Button variant="secondary">Secundário</Button>
            <Button variant="outline">Outline</Button>
            <Button variant="ghost">Ghost</Button>
            <Button variant="destructive">Destrutivo</Button>
            <Button variant="link">Link</Button>
            <Button loading>A processar</Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Distintivos e diálogos</CardTitle>
            <CardDescription>Estados e sobreposições.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap gap-2">
              <Badge>Padrão</Badge>
              <Badge variant="success">Sucesso</Badge>
              <Badge variant="warning">Aviso</Badge>
              <Badge variant="destructive">Erro</Badge>
              <Badge variant="secondary">Neutro</Badge>
            </div>
            <Separator />
            <div className="flex flex-wrap gap-3">
              <Dialog>
                <DialogTrigger asChild>
                  <Button variant="outline">Abrir diálogo</Button>
                </DialogTrigger>
                <DialogContent>
                  <DialogHeader>
                    <DialogTitle>Exemplo de diálogo</DialogTitle>
                    <DialogDescription>
                      Diálogo acessível com sobreposição, foco preso e animação.
                    </DialogDescription>
                  </DialogHeader>
                  <DialogFooter>
                    <Button onClick={() => notify.success('Ação confirmada')}>Confirmar</Button>
                  </DialogFooter>
                </DialogContent>
              </Dialog>
              <Button variant="destructive" onClick={handleConfirm}>
                Confirmar eliminação
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Formulário</CardTitle>
          <CardDescription>React Hook Form + Zod com os controlos do Design System.</CardDescription>
        </CardHeader>
        <CardContent>
          <Form {...form}>
            <form onSubmit={form.handleSubmit(onSubmit)} className="grid grid-cols-1 gap-5 md:grid-cols-2">
              <FormField
                control={form.control}
                name="full_name"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Nome do cliente</FormLabel>
                    <FormControl>
                      <Input placeholder="Nome completo" {...field} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />

              <FormField
                control={form.control}
                name="development"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Empreendimento</FormLabel>
                    <Select value={field.value} onValueChange={field.onChange}>
                      <FormControl>
                        <SelectTrigger>
                          <SelectValue placeholder="Selecione" />
                        </SelectTrigger>
                      </FormControl>
                      <SelectContent>
                        <SelectItem value="vila-cumbula">Vila Cumbula</SelectItem>
                        <SelectItem value="talatona">Talatona</SelectItem>
                        <SelectItem value="kilamba">Kilamba</SelectItem>
                      </SelectContent>
                    </Select>
                    <FormMessage />
                  </FormItem>
                )}
              />

              <FormField
                control={form.control}
                name="notes"
                render={({ field }) => (
                  <FormItem className="md:col-span-2">
                    <FormLabel>Notas</FormLabel>
                    <FormControl>
                      <Textarea placeholder="Observações adicionais" {...field} />
                    </FormControl>
                    <FormDescription>Campo opcional.</FormDescription>
                    <FormMessage />
                  </FormItem>
                )}
              />

              <FormField
                control={form.control}
                name="active"
                render={({ field }) => (
                  <FormItem className="flex items-center justify-between rounded-lg border p-3">
                    <div className="space-y-0.5">
                      <FormLabel>Cliente ativo</FormLabel>
                      <FormDescription>Define a visibilidade nas listagens.</FormDescription>
                    </div>
                    <FormControl>
                      <Switch checked={field.value} onCheckedChange={field.onChange} />
                    </FormControl>
                  </FormItem>
                )}
              />

              <FormField
                control={form.control}
                name="terms"
                render={({ field }) => (
                  <FormItem className="flex items-center gap-3 rounded-lg border p-3">
                    <FormControl>
                      <Checkbox checked={field.value} onCheckedChange={field.onChange} />
                    </FormControl>
                    <div className="space-y-0.5">
                      <FormLabel>Aceito os termos</FormLabel>
                      <FormMessage />
                    </div>
                  </FormItem>
                )}
              />

              <div className="md:col-span-2">
                <Button type="submit">
                  <Save className="h-4 w-4" />
                  Guardar
                </Button>
              </div>
            </form>
          </Form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Tabela de dados</CardTitle>
          <CardDescription>DataTable reutilizável com colunas configuráveis.</CardDescription>
        </CardHeader>
        <CardContent>
          <DataTable columns={demoColumns} data={demoRows} getRowId={(row) => row.id} />
        </CardContent>
      </Card>
    </div>
  )
}
