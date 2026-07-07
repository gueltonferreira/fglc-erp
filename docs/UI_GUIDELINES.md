# UI Guidelines — FGLC ERP

Directrizes de interface baseadas no Design System **implementado** no frontend.

---

## 1. Stack de UI

| Tecnologia | Uso |
|------------|-----|
| React 19 | Componentes e páginas |
| TailwindCSS | Estilos utilitários |
| shadcn/ui | Primitivos em `components/ui/` |
| Lucide React | Ícones |
| React Hook Form + Zod | Formulários (onde aplicável) |
| Sonner | Notificações toast |

Documentação técnica detalhada de tokens: ver também `docs/DESIGN_SYSTEM.md` (legado).

---

## 2. Tema e cores

- Tema **claro** e **escuro** via `ThemeProvider`.
- Cores definidas como variáveis CSS em `frontend/src/index.css`.
- **Regra:** usar tokens semânticos (`primary`, `muted`, `destructive`, `success`, `warning`), nunca cores Tailwind fixas (`bg-green-600`).

| Token | Uso |
|-------|-----|
| `primary` | Acções principais, marca |
| `secondary` | Acções secundárias |
| `muted` | Texto e fundos discretos |
| `destructive` | Eliminar, cancelar |
| `success` | Estados positivos |
| `warning` | Alertas pendentes |
| `sidebar*` | Navegação lateral |

---

## 3. Tipografia

- Fonte: **Inter** (`index.html`).
- Componente `Typography` com variantes: `display`, `h1`–`h4`, `lead`, `p`, `muted`, `caption`.

---

## 4. Layout da aplicação

### Estrutura

```text
ProtectedShell
├── Sidebar (navegação por grupos)
├── Navbar (utilizador, tema, acções)
└── Conteúdo (Outlet)
```

### Navegação actual (`config/navigation.ts`)

| Grupo | Itens |
|-------|-------|
| Principal | Dashboard |
| Comercial | Pipeline, Leads, Agenda, Empreendimentos, Clientes, Lotes |
| Sistema | Utilizadores |

Cada item exige permissão (`permission`); itens sem permissão não aparecem.

### Providers globais

- `CommandMenuProvider` — paleta de comandos (⌘K).
- `KeyboardShortcutsProvider` — atalhos.
- `ConfirmProvider` — diálogos de confirmação.

---

## 5. Componentes

### 5.1 Primitivos (`components/ui/`)

Botões, inputs, selects, tabelas, diálogos, badges, cards, tooltips, etc.

Variantes de botão: `default`, `outline`, `destructive`, `ghost`, `link`. Suporte a `loading`.

### 5.2 Compostos (`components/common/`)

| Componente | Uso |
|------------|-----|
| `DataTable` | Tabelas de listagem |
| `SearchInput` | Pesquisa com debounce |
| `RowActions` | Editar/eliminar por linha |
| `Breadcrumb` | Navegação contextual |
| `QuickActions` | Acções rápidas na navbar |

### 5.3 CRM (`components/crm/`)

| Componente | Uso |
|------------|-----|
| `LeadCard` | Cartão no pipeline |
| `PipelineBoard` | Kanban com drag & drop |
| `LeadDetailSheet` | Detalhe do lead (contactos, follow-ups, workflow) |

### 5.4 Workflow (`components/workflow/`)

| Componente | Uso |
|------------|-----|
| `WorkflowPanel` | Estado, transições, lote, histórico |
| `WorkflowTimeline` | Linha temporal de transições |
| `WorkflowStateBadge` | Badge do estado actual |

---

## 6. Páginas

| Rota | Página | Permissão |
|------|--------|-----------|
| `/login` | Login | Pública |
| `/dashboard` | Dashboard | `dashboard.view` |
| `/crm/pipeline` | Pipeline | `leads.view` |
| `/crm/leads` | Leads | `leads.view` |
| `/crm/agenda` | Agenda | `crm.agenda.view` |
| `/developments` | Empreendimentos | `developments.view` |
| `/clients` | Clientes | `clients.view` |
| `/lots` | Lotes | `lots.view` |
| `/users` | Utilizadores | `users.view` |
| `/design-system` | Design System (dev) | Autenticado |

---

## 7. Permissões na UI

```tsx
import { Can } from '@/components/auth/Can'
import { PERMISSIONS } from '@/types/auth'

<Can permission={PERMISSIONS.LEADS_CREATE}>
  <Button>Novo lead</Button>
</Can>
```

Rotas protegidas:

```tsx
<Route element={<ProtectedRoute permission={PERMISSIONS.CLIENTS_VIEW} />}>
  <Route path="/clients" element={<ClientsPage />} />
</Route>
```

---

## 8. Feedback ao utilizador

- **Sucesso/erro:** `notify.success()` / `notify.error()` (Sonner).
- **Loading:** prop `loading` em `Button`; estados `isPending` do React Query.
- **Confirmação:** `ConfirmProvider` antes de eliminações.

---

## 9. Formulários e listagens

- Modais/diálogos para criar e editar entidades.
- Listagens com pesquisa; dados via React Query.
- Padrão CRUD: tabela + botão "Novo" + `RowActions`.

---

## 10. Boas práticas adoptadas

1. Tokens semânticos em vez de cores hardcoded.
2. Componentes reutilizáveis antes de markup ad-hoc.
3. Texto em português (PT) na interface.
4. Ícones Lucide consistentes com labels.
5. Responsividade via Tailwind (`md:`, `lg:`).

---

## Planned

- Paginação visual consistente em todas as listagens.
- `RowActions` com gate `Can` por permissão de acção.
- Páginas para contratos, pagamentos, documentos e auditoria.
- Mapa/GIS de lotes.
- Portal do cliente (UI separada).
- Storybook ou catálogo de componentes interactivo.
- Testes visuais e de acessibilidade (WCAG).
