# FGLC ERP — Design System

Design System proprietário do FGLC ERP, construído sobre **React + TailwindCSS + shadcn/ui** (componentes escritos à mão, sem templates de terceiros). Todos os componentes usam tokens semânticos, suportam tema claro/escuro e são prontos para produção.

## 1. Cores institucionais

A identidade é verde institucional sobre superfícies neutras. As cores são definidas como variáveis CSS em `frontend/src/index.css` e expostas ao Tailwind em `frontend/tailwind.config.js`. **Nunca** use cores fixas (ex.: `bg-green-600`); use sempre os tokens semânticos.

### Tokens semânticos

| Token | Uso | Claro (HSL) | Escuro (HSL) |
|-------|-----|-------------|--------------|
| `background` / `foreground` | Fundo e texto base | `0 0% 100%` / `224 24% 12%` | `224 28% 6%` / `0 0% 98%` |
| `card` / `card-foreground` | Superfície de cartões | `0 0% 100%` | `224 24% 9%` |
| `popover` / `popover-foreground` | Menus, dropdowns, command | `0 0% 100%` | `224 24% 9%` |
| `primary` / `primary-foreground` | Ação principal (verde) | `142 72% 33%` | `142 69% 46%` |
| `secondary` / `secondary-foreground` | Ação secundária | `150 20% 96%` | `222 16% 16%` |
| `muted` / `muted-foreground` | Texto/fundos discretos | `220 14% 96%` / `220 9% 46%` | `222 16% 16%` |
| `accent` / `accent-foreground` | Destaques, hover de menu | `142 45% 94%` | `142 32% 18%` |
| `destructive` | Ações perigosas | `0 72% 51%` | `0 63% 47%` |
| `success` | Estados positivos | `142 72% 33%` | `142 69% 46%` |
| `warning` | Alertas | `38 92% 50%` | `38 90% 55%` |
| `border` / `input` / `ring` | Bordas, inputs, foco | `220 13% 91%` | `222 14% 18%` |
| `sidebar*` | Superfície da navegação | `0 0% 100%` | `224 26% 8%` |

### Paleta de marca

A escala `brand` (verde) está disponível como utilitário Tailwind (`bg-brand-500`, etc.) e alimenta o `primary`. Uso recomendado apenas em elementos de marca (logo, gradientes de login), preferindo `primary` no resto da aplicação.

```
brand-50  #f0fdf4   brand-500 #22c55e   brand-900 #14532d
brand-100 #dcfce7   brand-600 #16a34a   brand-950 #052e16
brand-300 #86efac   brand-700 #15803d
```

## 2. Tipografia

Fonte **Inter** (carregada em `index.html`). Use o componente `Typography` para consistência.

```tsx
import { Typography } from '@/components/ui/typography'

<Typography variant="display">Título de página</Typography>
<Typography variant="h2">Secção</Typography>
<Typography variant="lead">Subtítulo introdutório.</Typography>
<Typography variant="p">Parágrafo padrão.</Typography>
<Typography variant="muted">Texto auxiliar.</Typography>
<Typography variant="caption">RÓTULO</Typography>
```

Variantes: `display`, `h1`, `h2`, `h3`, `h4`, `lead`, `p`, `large`, `small`, `muted`, `caption`.
Cada variante tem uma tag semântica por defeito, ajustável via `as` ou `asChild`.

## 3. Componentes

Todos ficam em `frontend/src/components/ui` (primitivos) e `frontend/src/components/common` (compostos reutilizáveis).

### Botões — `@/components/ui/button`

```tsx
<Button>Guardar</Button>
<Button variant="outline">Cancelar</Button>
<Button variant="destructive">Eliminar</Button>
<Button variant="ghost" size="icon"><Icon /></Button>
<Button loading>A processar</Button>
```

Variantes: `default`, `destructive`, `outline`, `secondary`, `ghost`, `link`. Tamanhos: `default`, `sm`, `lg`, `icon`. Suporta `asChild` e `loading`.

### Inputs e controlos de formulário

- `input` — campo de texto (`error` opcional).
- `textarea` — área de texto (`error` opcional).
- `select` — seleção acessível (Radix): `Select`, `SelectTrigger`, `SelectValue`, `SelectContent`, `SelectItem`.
- `checkbox` — caixa de verificação.
- `switch` — interruptor booleano.
- `label` — rótulo acessível.

```tsx
<Select>
  <SelectTrigger><SelectValue placeholder="Empreendimento" /></SelectTrigger>
  <SelectContent>
    <SelectItem value="vila-cumbula">Vila Cumbula</SelectItem>
  </SelectContent>
</Select>
```

### Cards — `@/components/ui/card`

`Card`, `CardHeader`, `CardTitle`, `CardDescription`, `CardContent`, `CardFooter`.

### Diálogos

- `dialog` — `Dialog`, `DialogTrigger`, `DialogContent`, `DialogHeader`, `DialogTitle`, `DialogDescription`, `DialogFooter`.
- Confirmação assíncrona via `useConfirm()` (`@/components/providers/ConfirmProvider`):

```tsx
const confirm = useConfirm()
const ok = await confirm({ title: 'Eliminar?', destructive: true })
```

### Formulários — `@/components/ui/form`

Integração tipada com **React Hook Form** + validação Zod.

```tsx
const form = useForm<Schema>({ resolver: zodResolver(schema) })

<Form {...form}>
  <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
    <FormField
      control={form.control}
      name="full_name"
      render={({ field }) => (
        <FormItem>
          <FormLabel>Nome</FormLabel>
          <FormControl><Input {...field} /></FormControl>
          <FormDescription>Nome completo do cliente.</FormDescription>
          <FormMessage />
        </FormItem>
      )}
    />
    <Button type="submit">Guardar</Button>
  </form>
</Form>
```

### Tabelas

- Primitivos `@/components/ui/table`: `Table`, `TableHeader`, `TableBody`, `TableRow`, `TableHead`, `TableCell`, `TableFooter`, `TableCaption`.
- Composto `@/components/common/DataTable` — tabela orientada a dados com colunas configuráveis, estado de carregamento (skeleton) e estado vazio:

```tsx
<DataTable
  data={clients}
  getRowId={(c) => c.id}
  loading={isLoading}
  columns={[
    { key: 'name', header: 'Nome', cell: (c) => c.full_name },
    { key: 'total', header: 'Total', align: 'right', cell: (c) => formatCurrency(c.total) },
  ]}
/>
```

### Feedback

- `@/components/feedback/LoadingScreen` — ecrã de carregamento e `InlineLoader`.
- `@/components/feedback/Skeletons` — skeletons de dashboard, tabela e cartões.
- `skeleton` — bloco base com shimmer.
- Notificações via `notify` (`@/lib/notify`) sobre `sonner`.

### Outros primitivos

`badge`, `avatar`, `tooltip`, `separator`, `dropdown-menu`, `command` (pesquisa global ⌘K), `kbd`.

## 4. Princípios

1. **Tokens primeiro** — cores/espaçamentos via tokens semânticos, nunca valores fixos.
2. **Acessibilidade** — todos os controlos interativos assentam em Radix UI.
3. **Composição** — componentes pequenos e combináveis; lógica partilhada em `common/` e `providers/`.
4. **Sem duplicação** — reutilizar `Typography`, `DataTable`, `Form*` em vez de recriar marcação.
5. **Tema** — tudo funciona em claro e escuro sem alterações de código.

## 5. Utilitário `cn`

`@/lib/utils` exporta `cn()` (clsx + tailwind-merge) para compor classes com override previsível, além de `formatCurrency`, `formatNumber` e `getInitials`. A configuração regional (`pt-MZ`, símbolo `Mt`) está centralizada em `@/lib/locale` através de `formatMetical`.
