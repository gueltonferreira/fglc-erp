# Sprint 1 — Relatório de Entrega

**FGLC ERP** · Fundação, Design System, Autenticação e CRUD operacional.

---

## 1. Estrutura de pastas

```
fglc-erp/
├── backend/
│   ├── alembic/versions/          # Migrations 001–005
│   └── app/
│       ├── api/
│       │   ├── deps.py              # Dependências FastAPI (auth, DB)
│       │   └── v1/
│       │       ├── auth.py
│       │       ├── users.py
│       │       ├── roles.py
│       │       ├── developments.py
│       │       ├── clients.py
│       │       ├── lots.py
│       │       ├── dashboard.py
│       │       └── router.py
│       ├── core/                    # config, database, security, permissions
│       ├── models/                  # User, RBAC, real_estate + mixins
│       ├── schemas/                 # Pydantic (auth, user, CRUD, paginação)
│       ├── services/                # Lógica de negócio + soft delete
│       ├── scripts/                 # seed_admin, seed_rbac
│       └── main.py
├── database/                        # Scripts SQL auxiliares
├── docker/                          # Configuração Docker
├── docs/
│   ├── ARCHITECTURE.md
│   ├── AUTH.md
│   ├── DATABASE.md
│   ├── DESIGN_SYSTEM.md
│   └── SPRINT1.md                   # Este documento
├── frontend/
│   └── src/
│       ├── components/
│       │   ├── auth/                # Can (RBAC)
│       │   ├── charts/              # Gráficos (reservados p/ Sprint 2+)
│       │   ├── common/              # Logo, Breadcrumb, DataTable, etc.
│       │   ├── crud/                # SearchInput, RowActions
│       │   ├── dashboard/           # StatCard
│       │   ├── feedback/            # Loading, Skeletons
│       │   ├── layout/              # Sidebar, Navbar, AppLayout
│       │   ├── providers/           # Query, Confirm, CommandMenu, Shortcuts
│       │   └── ui/                  # Design System (shadcn-style)
│       ├── config/navigation.ts
│       ├── contexts/                # Auth, Theme, Sidebar
│       ├── hooks/
│       ├── lib/
│       ├── pages/                   # Login, Dashboard, CRUD, Design System
│       ├── routes/
│       ├── schemas/
│       ├── services/                # api, auth, resources
│       └── types/
├── scripts/
├── uploads/                         # Armazenamento de ficheiros
├── docker-compose.yml
└── README.md
```

---

## 2. Rotas (Frontend)

| Rota | Página | Acesso |
|------|--------|--------|
| `/login` | LoginPage | Público |
| `/dashboard` | DashboardPage | Autenticado |
| `/design-system` | DesignSystemPage | Autenticado (referência interna) |
| `/developments` | DevelopmentsPage | `developments.view` |
| `/clients` | ClientsPage | `clients.view` |
| `/lots` | LotsPage | `lots.view` |
| `/users` | UsersPage | `users.view` |
| `/` | Redirect → `/dashboard` | — |

---

## 3. API (Backend)

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| POST | `/api/v1/auth/login` | Login (JWT) |
| POST | `/api/v1/auth/refresh` | Renovar token |
| POST | `/api/v1/auth/logout` | Logout |
| GET | `/api/v1/auth/me` | Utilizador atual + permissões |
| GET/POST/PATCH/DELETE | `/api/v1/users` | CRUD utilizadores |
| GET | `/api/v1/users/me` | Perfil |
| GET | `/api/v1/roles` | Listagem de perfis |
| GET/POST/PATCH/DELETE | `/api/v1/developments` | CRUD empreendimentos |
| GET/POST/PATCH/DELETE | `/api/v1/clients` | CRUD clientes |
| GET/POST/PATCH/DELETE | `/api/v1/lots` | CRUD lotes (`?development_id`, `?status`, `?search`) |
| GET | `/api/v1/dashboard/stats` | Estatísticas reais (contagens) |

Todas as listagens suportam paginação (`page`, `page_size`) e soft delete (`deleted_at`).

---

## 4. Componentes criados

### Design System (`components/ui/`)
`button`, `card`, `badge`, `skeleton`, `separator`, `avatar`, `tooltip`, `input`, `label`, `textarea`, `select`, `checkbox`, `switch`, `dialog`, `dropdown-menu`, `command`, `form`, `table`, `typography`, `kbd`, `sonner`

### Layout
- `Sidebar` — recolhível (desktop) + drawer (mobile), filtro por permissão
- `Navbar` — pesquisa global (⌘K), ações rápidas, tema, perfil, logout
- `AppLayout` / `ProtectedShell` — shell autenticado

### Reutilizáveis
- `DataTable`, `PageHeader`, `Breadcrumb`, `SearchInput`, `RowActions`
- `StatCard`, `Logo`, `ThemeToggle`, `QuickActions`
- `LoadingScreen`, `Skeletons`
- `Can` — renderização condicional por permissão

### Providers
- `QueryProvider` (React Query)
- `ConfirmProvider`, `CommandMenuProvider`, `KeyboardShortcutsProvider`
- `AuthProvider`, `ThemeProvider`, `SidebarProvider`

### Páginas
- `LoginPage` — autenticação com validação Zod
- `DashboardPage` — KPIs reais da API
- `DevelopmentsPage`, `ClientsPage`, `LotsPage`, `UsersPage` — CRUD completo
- `DesignSystemPage` — catálogo visual de componentes

---

## 5. Stack técnica

| Camada | Tecnologias |
|--------|-------------|
| Frontend | React 19, Vite, TypeScript, TailwindCSS, shadcn/ui, Lucide, React Query, Framer Motion, sonner, cmdk |
| Backend | FastAPI, SQLAlchemy 2 (async), Alembic, PostgreSQL, JWT |
| Infra | Docker Compose, Nginx (prod) |

---

## 6. O que ainda falta (Sprint 2+)

### Módulos fora de escopo Sprint 1
- Contratos
- Pagamentos / recebíveis
- Recibos
- Mapa interativo de lotes
- KPIs financeiros (Receita Prevista, Recebida, Saldo) — dependem de contratos/pagamentos

### Melhorias técnicas
- Página de perfil / configurações (`/settings` referenciada na Navbar)
- Notificações reais (auditoria ou eventos de negócio)
- Testes automatizados (API + E2E)
- Seed opcional de empreendimento "Vila Cumbula" (sem lotes fictícios)
- Upload de documentos por lote/cliente
- Histórico de lotes e colunas Cliente/Documentos na tabela
- Permissões granulares nos botões de ação (editar/eliminar) via `Can`
- CI/CD e monitorização

### Operação
```bash
docker compose up --build
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.scripts.seed_rbac
docker compose exec backend python -m app.scripts.seed_admin
```

---

## 7. Decisões de arquitetura

1. **Sem dados fictícios** — Dashboard e tabelas consomem apenas a API; notificações mock removidas.
2. **Soft delete** — Todas as entidades principais com `deleted_at`; listagens filtram registos activos.
3. **RBAC** — Permissões por código (`module.action`); superuser tem acesso total.
4. **Paginação padronizada** — `PaginatedResponse[T]` no backend e hooks React Query no frontend.
5. **Preparado para produção** — Separação schemas/services/routers, tipos TypeScript espelhados, Docker multi-stage.

---

*Sprint 1 concluída — base sólida para evolução comercial e financeira.*
