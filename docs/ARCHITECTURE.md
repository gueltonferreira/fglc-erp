# Arquitectura — FGLC ERP

> **Canonical:** [`docs/01_ARCHITECTURE.md`](./01_ARCHITECTURE.md) — Zentra Platform architecture.

Documentação da arquitectura **actual** do repositório.

---

## 1. Visão geral

```text
┌─────────────────┐     JWT      ┌─────────────────┐    asyncpg    ┌─────────────────┐
│  React (Vite)   │ ──────────▶  │  FastAPI        │ ────────────▶ │  PostgreSQL 16  │
│  frontend/      │   REST       │  backend/       │   SQLAlchemy  │                 │
└─────────────────┘              └─────────────────┘               └─────────────────┘
```

- **Frontend:** SPA React com React Router e React Query.
- **Backend:** API monolítica modular em FastAPI.
- **Persistência:** PostgreSQL com Alembic para migrations.

---

## 2. Estrutura do repositório

```text
fglc-erp/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # Rotas HTTP (auth, users, developments, clients, lots, dashboard)
│   │   ├── core/            # Config, database, security, permissions
│   │   ├── models/          # ORM SQLAlchemy
│   │   ├── schemas/         # DTOs Pydantic (módulos legados)
│   │   ├── services/        # Serviços de domínio legados
│   │   └── modules/
│   │       ├── crm/         # CRM comercial (DDD-lite)
│   │       └── workflow/    # Workflow Engine (Clean Architecture)
│   └── alembic/versions/    # Migrations 001–008
├── frontend/
│   └── src/
│       ├── components/      # UI, layout, CRM, workflow
│       ├── pages/           # Páginas por rota
│       ├── services/        # Clientes HTTP (api, crm, workflow, resources)
│       ├── contexts/        # Auth, tema, sidebar
│       └── types/           # Tipos TypeScript
├── database/                # init.sql
├── docs/                    # Documentação
├── uploads/                 # Ficheiros (volume Docker)
└── docker-compose.yml
```

---

## 3. Backend — camadas

### 3.1 Rotas legadas (`app/api/v1/`)

Padrão: **Router → Service → Model/Schema**.

| Router | Service | Domínio |
|--------|---------|---------|
| `auth.py` | inline + `UserService` | Identity |
| `users.py` | `UserService` | Identity |
| `roles.py` | `PermissionService` | Identity |
| `developments.py` | `DevelopmentService` | Real Estate |
| `clients.py` | `ClientService` | CRM / Real Estate |
| `lots.py` | `LotService` | Real Estate |
| `dashboard.py` | `DashboardService` | Reports |

### 3.2 Módulo CRM (`app/modules/crm/`)

```text
crm/
├── api/           # FastAPI routers
├── schemas/       # Pydantic request/response
├── services/      # Lógica de negócio
└── constants.py   # Enums e labels
```

Integração com Workflow: `LeadService` inicia workflow ao criar lead e sincroniza estados.

### 3.3 Módulo Workflow (`app/modules/workflow/`)

Arquitectura em camadas:

```text
workflow/
├── domain/           # State machine, value objects, events, ports, exceptions
├── application/      # WorkflowApplicationService (casos de uso)
├── infrastructure/   # Repositório SQLAlchemy, auditoria, event dispatcher
├── definitions/      # Processos registados (sale_lot)
├── integrations/     # Guards/effects por domínio (CRM, Lote)
└── api/              # instances (genérico) + sales (facade)
```

Fluxo de transição:

1. Validar estado terminal e transição no grafo (`WorkflowDefinition`).
2. Executar guards (regras de negócio).
3. Persistir `WorkflowTransition` e actualizar instância.
4. Executar effects (sync lead/lote).
5. Escrever `audit_logs` e `workflow_event_log`.
6. Publicar eventos de domínio (síncrono, persistido).

---

## 4. Autenticação e autorização

- **JWT** Bearer em `Authorization` header.
- Access token (~30 min) e refresh token (~7 dias), configuráveis.
- `require_permission()` em endpoints; `AuthenticatedUser` expõe `permissions`.
- RBAC: `roles` → `role_permissions` → `permissions`; overrides em `user_permissions`.
- Seed: `python -m app.scripts.seed_rbac` (Docker executa no arranque).

---

## 5. Frontend

### 5.1 Providers

`ThemeProvider` → `QueryProvider` → `AuthProvider` → rotas.

`ProtectedShell`: `SidebarProvider`, `ConfirmProvider`, `CommandMenuProvider`, `KeyboardShortcutsProvider`, `AppLayout`.

### 5.2 Estado servidor

React Query para cache e invalidação (`queryKey` por módulo: `crm`, `workflow`, `clients`, etc.).

### 5.3 Protecção de rotas

- `ProtectedRoute` — exige autenticação.
- `ProtectedRoute permission={...}` — exige permissão específica.
- `Can` — renderização condicional por permissão.

---

## 6. Base de dados

- SQLAlchemy 2.0 async (`asyncpg`).
- `TimestampMixin`: `created_at`, `updated_at`, `deleted_at` (soft delete).
- UUID como chave primária.
- Ver `docs/DATABASE.md`.

---

## 7. Deploy

### Desenvolvimento (Docker)

```bash
docker compose up --build
```

Serviços: `db` (5432), `backend` (8000), `frontend` (5173).

Backend executa `alembic upgrade head` e `seed_rbac` no arranque.

### Produção

`docker-compose.prod.yml` — frontend buildado com Nginx, proxy para API.

---

## 8. Convenções

| Aspecto | Convenção |
|---------|-----------|
| API prefix | `/api/v1` |
| Paginação | `skip`, `limit` (máx. 200) |
| Erros HTTP | 401 auth, 403 permissão, 404 não encontrado, 409 conflito, 422 validação |
| Nomenclatura DB | `snake_case`, tabelas no plural |
| Módulos novos | `backend/app/modules/<nome>/` |

---

## Planned

- Extrair domínios Finance, Documents e GIS para módulos `app/modules/`.
- Outbox assíncrono real para `workflow_event_log` (notificações).
- Testes automatizados (unitários e integração).
- API pública versionada.
- Separação completa do kernel de workflow de regras de venda (`sale_lot`).
