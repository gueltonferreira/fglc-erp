# Relatório de Auditoria Técnica — FGLC ERP

| Campo | Valor |
|-------|-------|
| Produto | FGLC ERP |
| Empresa | FGLC Grupo |
| Empreendimento piloto | Vila Cumbula |
| Data do relatório | Julho 2026 |
| Versão do código | Pós-migration 008, Workflow Engine genérico |
| Âmbito | Auditoria técnica completa do repositório |

---

## 1. Resumo executivo

O **FGLC ERP** é um sistema ERP imobiliário web em desenvolvimento activo. A stack é moderna (FastAPI + PostgreSQL + React 19), com autenticação JWT, RBAC granular, módulos de CRM comercial e um Workflow Engine genérico para o ciclo de venda de lotes.

**Pontos fortes:**

- Arquitectura modular com separação crescente entre código legado (`app/api/v1`, `app/services`) e módulos DDD (`crm`, `workflow`).
- Workflow Engine com camadas domain/application/infrastructure bem definidas.
- Base de dados consistente (UUID, soft delete, timestamps, migrations versionadas).
- Frontend com design system (shadcn/ui), RBAC na UI e React Query.
- Tooling de qualidade configurado (Ruff, Black, mypy, pytest, ESLint, Prettier, Vitest, pre-commit).

**Riscos principais:**

- Duplicação de padrões arquitecturais (legado vs módulos).
- Módulos financeiros (contratos, pagamentos, recibos) existem apenas como ORM — sem API nem UI.
- Workflow Engine ainda acoplado ao domínio de venda no application service.
- Cobertura de testes mínima (smoke tests apenas).
- Sincronização bidireccional CRM ↔ Workflow com mapeamento parcial.

**Veredicto:** Fundação técnica sólida para a fase actual (CRM + venda de lotes). Não está pronto para módulos financeiros ou processos transversais sem evolução estrutural do Workflow Engine.

---

## 2. Stack tecnológica

| Camada | Tecnologia | Versão / notas |
|--------|------------|----------------|
| Backend runtime | Python | 3.12 (Docker) |
| API framework | FastAPI | 0.115.6 |
| ORM | SQLAlchemy | 2.0 async (`asyncpg`) |
| Migrations | Alembic | 8 revisions (001–008) |
| Validação | Pydantic | v2 |
| Auth | JWT (python-jose) | Access ~30 min, refresh ~7 dias |
| Frontend runtime | React | 19 |
| Build | Vite | 6 |
| Estilos | TailwindCSS | 3.4 + shadcn/ui |
| Estado servidor | TanStack React Query | 5 |
| Formulários | React Hook Form + Zod | — |
| Base de dados | PostgreSQL | 16 |
| Infraestrutura | Docker Compose | Dev + prod (Nginx) |

---

## 3. Arquitectura do sistema

### 3.1 Diagrama de alto nível

```text
┌─────────────────┐     JWT/REST    ┌─────────────────┐    asyncpg    ┌─────────────────┐
│  React (Vite)   │ ──────────────▶ │  FastAPI        │ ────────────▶ │  PostgreSQL 16  │
│  frontend/      │                 │  backend/       │  SQLAlchemy   │                 │
└─────────────────┘                 └─────────────────┘               └─────────────────┘
         │                                    │
         │  Axios + interceptors              │  Alembic migrations
         │  React Query cache                 │  Seed RBAC no arranque
         └────────────────────────────────────┘
```

### 3.2 Padrões arquitecturais

| Padrão | Onde | Estado |
|--------|------|--------|
| Monólito modular | Repositório inteiro | Implementado |
| Router → Service → Model | `app/api/v1/`, `app/services/` | Legado, funcional |
| DDD-lite | `app/modules/crm/` | Implementado |
| Clean Architecture | `app/modules/workflow/` | Implementado |
| Ports & Adapters | Workflow (repository, audit, events, guards, effects) | Implementado |
| Outbox (parcial) | `workflow_event_log` | Persistido, sem dispatcher assíncrono |
| RBAC | `permissions.py` + `require_permission` | Implementado |

### 3.3 Estrutura de módulos backend

```text
backend/app/
├── api/v1/              # Rotas HTTP legadas
├── core/                # Config, DB, security, permissions
├── models/              # ORM SQLAlchemy (todos os domínios)
├── schemas/             # DTOs Pydantic legados
├── services/            # Lógica de negócio legada
├── scripts/             # Seeds (admin, RBAC)
└── modules/
    ├── crm/             # api → services → models
    └── workflow/        # domain → application → infrastructure
                         # definitions → integrations → api
```

---

## 4. Auditoria por domínio

### 4.1 Identity & Access Management

| Componente | Estado | Observações |
|------------|--------|-------------|
| Login JWT | ✓ | `POST /api/v1/auth/login` |
| Refresh token | ✓ | Interceptor Axios no frontend |
| CRUD utilizadores | ✓ | Com atribuição de perfil |
| RBAC (4 perfis) | ✓ | administrador, gerente, comercial, caixa |
| Permissões granulares | ✓ | ~40 permissões em `PermissionCode` |
| Overrides por utilizador | ✓ | `user_permissions` |
| Seed automático | ✓ | `seed_rbac` no Docker |
| UI `<Can>` | ✓ | Renderização condicional |
| MFA / SSO | — | Não implementado |

**Avaliação:** Módulo maduro para a fase actual. Perfil `caixa` existe no RBAC mas módulo financeiro não está activo.

### 4.2 Real Estate (Empreendimentos, Clientes, Lotes)

| Componente | Estado | Observações |
|------------|--------|-------------|
| CRUD empreendimentos | ✓ | Soft delete |
| CRUD clientes | ✓ | `client_number` automático na conversão |
| CRUD lotes | ✓ | Filtros por empreendimento e estado |
| Estados de lote | ✓ | available, reserved, in_payment, sold, blocked |
| Sync com workflow | ✓ | Via `SaleLotLotSyncEffect` |
| Contratos (ORM) | ◐ | Modelo existe, sem API |
| Pagamentos (ORM) | ◐ | Modelo existe, sem API |
| Recibos (ORM) | ◐ | Modelo existe, sem API |
| Documentos (ORM) | ◐ | Anexável a transições de workflow |
| Seed Vila Cumbula | — | Não implementado |

**Avaliação:** Operação base funcional. Cadeia financeira (`contracts → payments → receipts`) é apenas schema.

### 4.3 CRM Comercial

| Componente | Estado | Observações |
|------------|--------|-------------|
| Leads (CRUD) | ✓ | Com pipeline de estados |
| Pipeline Kanban | ✓ | Drag & drop com sync de estado |
| Agenda comercial | ✓ | Eventos com data/hora |
| Contactos | ✓ | Por lead |
| Follow-ups | ✓ | Com tipo e resultado |
| Lembretes | ✓ | Com data de vencimento |
| Conversão lead → cliente | ✓ | Automática e manual |
| Integração workflow | ✓ | Start + sync bidireccional |
| Tabela `reservations` | — | Não existe |
| Alertas de reserva (15 dias) | — | Não implementado |

**Avaliação:** Sprint 2 entregue com integração workflow. Mapeamento lead ↔ workflow é parcial (`LEAD_STATUS_TO_WORKFLOW`).

### 4.4 Workflow Engine

| Componente | Estado | Observações |
|------------|--------|-------------|
| Máquina de estados genérica | ✓ | `WorkflowDefinition` |
| Processo `sale_lot` | ✓ | 12 estados, fluxo linear |
| API genérica (`/instances`) | ✓ | Start, transition, definitions |
| API facade (`/sales`) | ✓ | Conveniência para venda |
| Guards (4) | ✓ | Cancel, lot, client, availability |
| Effects (3) | ✓ | Timestamps, lot sync, lead sync |
| Auditoria por transição | ✓ | `audit_logs` + `workflow_transitions` |
| Documentos em transição | ✓ | `workflow_transition_documents` |
| Localização em transição | ✓ | lat/lng/label |
| Eventos de domínio | ✓ | Outbox em `workflow_event_log` |
| Notificações | ◐ | Stub apenas |
| Processos adicionais | — | DUAT, titularidade, arrendamento, obras, atendimento |

**Avaliação:** Fundação promissora, não pronta como componente central transversal. Ver `workflow-report.md`.

### 4.5 Dashboard & Relatórios

| Componente | Estado | Observações |
|------------|--------|-------------|
| Contagens (leads, clientes, lotes) | ✓ | `DashboardService` |
| Gráficos (frontend) | ✓ | AreaChart, BarChart, DonutChart |
| Relatórios exportáveis | — | Não implementado |
| KPIs financeiros | — | Não implementado |

### 4.6 Frontend

| Componente | Estado | Observações |
|------------|--------|-------------|
| Layout (sidebar, navbar) | ✓ | Responsivo, tema claro/escuro |
| Design System (shadcn/ui) | ✓ | 20+ componentes UI |
| Rotas protegidas | ✓ | Auth + permissão |
| Command menu (⌘K) | ✓ | Navegação rápida |
| Atalhos de teclado | ✓ | Provider dedicado |
| Paginação real | ◐ | API suporta, UI parcial |
| Testes (Vitest) | ◐ | Smoke test de utilidades |
| TypeScript strict | ✓ | `strict: true` + unused checks |

---

## 5. Base de dados

### 5.1 Princípios

- Chaves primárias UUID.
- Soft delete via `deleted_at` (NULL = activo).
- Timestamps `created_at` / `updated_at` automáticos.
- Moeda: `NUMERIC(14, 2)` em Metical (Mt).
- Índices parciais para unicidade com soft delete.

### 5.2 Tabelas por domínio

| Domínio | Tabelas | Com API |
|---------|---------|:-------:|
| Identity | users, roles, permissions, role_permissions, user_permissions | Sim |
| Real Estate | developments, clients, lots | Sim |
| Real Estate (ORM only) | contracts, payments, receipts, documents | Não |
| CRM | leads, commercial_contacts, commercial_follow_ups, commercial_agenda_events, commercial_reminders | Sim |
| Workflow | workflow_instances, workflow_transitions, workflow_transition_documents, workflow_event_log | Sim |
| Auditoria | audit_logs | Parcial |

### 5.3 Migrations

| Rev | Conteúdo |
|-----|----------|
| 001 | users |
| 002 | Real estate (developments, clients, lots, contracts, payments, receipts, documents, audit_logs) |
| 003 | RBAC |
| 004 | Índices e normalização |
| 005 | `lot_type` em lots |
| 006 | CRM comercial |
| 007 | Workflow inicial (sale-specific) |
| 008 | Workflow genérico (subject_type/id, event log, documentos, observações) |

---

## 6. API

### 6.1 Convenções

| Aspecto | Valor |
|---------|-------|
| Prefixo | `/api/v1` |
| Auth | Bearer JWT |
| Paginação | `skip`, `limit` (máx. 200) |
| Erros | 401 auth, 403 permissão, 404 não encontrado, 409 conflito, 422 validação |
| OpenAPI | `/api/docs` |

### 6.2 Endpoints por módulo

| Módulo | Prefixo | Endpoints (aprox.) |
|--------|---------|-------------------|
| Auth | `/auth` | login, refresh, me, permissions, logout |
| Users | `/users` | CRUD |
| Roles | `/roles` | list, permissions |
| Developments | `/developments` | CRUD |
| Clients | `/clients` | CRUD + search |
| Lots | `/lots` | CRUD + filtros |
| Dashboard | `/dashboard` | stats |
| CRM | `/crm` | leads, contacts, follow-ups, agenda, reminders |
| Workflow (genérico) | `/workflow/instances` | definitions, start, transition |
| Workflow (venda) | `/workflow/sales` | start, link, transition, allowed |
| Health | `/health` | health check |

---

## 7. Segurança

| Aspecto | Estado | Detalhe |
|---------|--------|---------|
| Passwords | ✓ | bcrypt via passlib |
| JWT secret | ⚠ | Default em `.env.example` — deve ser alterado em produção |
| CORS | ✓ | Configurável via `CORS_ORIGINS` |
| RBAC em todos os endpoints | ✓ | `require_permission` |
| Soft delete | ✓ | Previne perda acidental |
| SQL injection | ✓ | SQLAlchemy parametrizado |
| Rate limiting | — | Não implementado |
| Audit trail completo | ◐ | Activo em workflow; parcial em CRUDs legados |
| HTTPS | ◐ | Depende de configuração Nginx em produção |

---

## 8. Qualidade de código

### 8.1 Backend

| Ferramenta | Configuração | Estado |
|------------|--------------|--------|
| Ruff | `backend/pyproject.toml` | Configurado |
| Black | `backend/pyproject.toml` | Configurado |
| mypy | `backend/pyproject.toml` (gradual) | Configurado |
| pytest | `backend/tests/` | 2 ficheiros de teste (smoke) |
| pre-commit | `.pre-commit-config.yaml` | Configurado |

### 8.2 Frontend

| Ferramenta | Configuração | Estado |
|------------|--------------|--------|
| ESLint | `frontend/eslint.config.js` | Configurado |
| Prettier | `frontend/.prettierrc.json` | Configurado |
| TypeScript strict | `tsconfig.app.json` | Activo |
| Vitest | `frontend/vitest.config.ts` | 1 ficheiro de teste (smoke) |

### 8.3 Git Hooks

- `pre-commit install` activa hooks para Ruff, Black, mypy, ESLint, Prettier e tsc.
- Hooks de frontend requerem `npm install` prévio.

---

## 9. Infraestrutura e deploy

### 9.1 Desenvolvimento

```bash
docker compose up --build
```

| Serviço | Porta | Função |
|---------|-------|--------|
| db | 5432 | PostgreSQL 16 |
| backend | 8000 | FastAPI + Alembic + seed |
| frontend | 5173 | Vite dev server |

### 9.2 Produção

- `docker-compose.prod.yml` — frontend buildado com Nginx, proxy para API.
- Variáveis sensíveis: `SECRET_KEY`, `POSTGRES_PASSWORD`, `CORS_ORIGINS`.

### 9.3 Volumes

- `uploads/` — ficheiros de clientes, contratos, recibos, Vila Cumbula.
- `docker/data/` — dados PostgreSQL (gitignored).

---

## 10. Dívida técnica identificada

| # | Item | Severidade | Impacto |
|---|------|------------|---------|
| 1 | Dois padrões arquitecturais (legado vs módulos) | Média | Confusão para novos developers; duplicação |
| 2 | Workflow acoplado a venda no application service | Alta | Impede novos processos sem alterar core |
| 3 | Módulos financeiros só como ORM | Alta | Bloqueia fase 3 do roadmap |
| 4 | Cobertura de testes mínima | Média | Regressões não detectadas automaticamente |
| 5 | Sincronização CRM ↔ Workflow parcial | Média | Estados podem divergir |
| 6 | `workflow/rules/` pasta legada vazia | Baixa | Confusão |
| 7 | Eventos sem dispatcher assíncrono | Média | Notificações não funcionais |
| 8 | Concorrência frágil no workflow (`version` sem lock) | Média | Transições simultâneas podem competir |
| 9 | Auditoria não activa em todos os CRUDs | Baixa | Rastreabilidade incompleta |
| 10 | Sem rate limiting | Baixa | Risco em produção |

---

## 11. Conformidade com o roadmap

| Fase | Estado | % estimado |
|------|--------|------------|
| Fase 0 — Fundação técnica | ✓ Concluída | 100% |
| Fase 1 — Operação imobiliária base | ◐ Parcial | ~75% |
| Fase 2 — CRM e workflow comercial | ◐ Parcial | ~80% |
| Fase 3 — Financeiro | — Planeada | 0% |
| Fase 4 — Documentos e DUAT | — Planeada | 0% |
| Fase 5 — GIS e relatórios | — Planeada | 0% |

---

## 12. Recomendações prioritárias

| Prioridade | Acção | Justificação |
|:----------:|-------|--------------|
| 1 | Desacoplar kernel de workflow do domínio de venda | Pré-requisito para novos processos |
| 2 | Implementar API de contratos e pagamentos | Desbloqueia fase financeira |
| 3 | Expandir cobertura de testes (workflow, CRM, auth) | Reduzir regressões |
| 4 | Completar sincronização CRM ↔ Workflow | Consistência de dados |
| 5 | Implementar outbox assíncrono real | Notificações e integrações |
| 6 | Migrar rotas legadas para módulos DDD | Consistência arquitectural |
| 7 | Adicionar locking optimista no workflow | Concorrência segura |
| 8 | Activar auditoria em todos os CRUDs | Rastreabilidade operacional |

---

## 13. Conclusão

O FGLC ERP possui uma **fundação técnica sólida** para a fase actual de desenvolvimento (CRM comercial + ciclo de venda de lotes). A stack é moderna, a base de dados é bem modelada e o Workflow Engine demonstra maturidade arquitectural crescente.

Os principais gaps são: **módulos financeiros inactivos**, **acoplamento residual no workflow**, **cobertura de testes mínima** e **ausência de processos transversais** (DUAT, titularidade, arrendamento, obras, atendimento).

A recomendação é **estabilizar o kernel de workflow** e **expandir testes** antes de avançar para a fase financeira, garantindo que o motor de processos se torna genuinamente transversal ao ERP.

---

*Relatório baseado exclusivamente no estado actual do código e documentação em `docs/`.*
