# Árvore do Projeto — FGLC ERP

Documento gerado a partir do estado actual do repositório.

| Campo | Valor |
|-------|-------|
| Data | Julho 2026 |
| Total de entradas | 308 ficheiros e pastas |
| Excluído da árvore | `node_modules/`, `.git/`, `__pycache__/`, `.venv/`, `dist/`, `coverage/`, caches de ferramentas |

---

## Raiz

```text
fglc-erp/
├── .env.example
├── .gitignore
├── .pre-commit-config.yaml
├── README.md
├── docker-compose.yml
├── docker-compose.prod.yml
├── backend/
├── database/
├── docker/
├── docs/
├── frontend/
├── scripts/
└── uploads/
```

---

## Árvore completa

```text
fglc-erp/
├── .env.example
├── .gitignore
├── .pre-commit-config.yaml
├── README.md
├── docker-compose.yml
├── docker-compose.prod.yml
│
├── backend/
│   ├── .dockerignore
│   ├── Dockerfile
│   ├── alembic.ini
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── alembic/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       ├── 001_create_users_table.py
│   │       ├── 002_create_real_estate_erp_tables.py
│   │       ├── 003_create_roles_rbac.py
│   │       ├── 004_soft_delete_indexes_normalization.py
│   │       ├── 005_add_lot_type.py
│   │       ├── 006_create_crm_tables.py
│   │       ├── 007_create_workflow_tables.py
│   │       └── 008_evolve_workflow_engine.py
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── deps.py
│   │   │   └── v1/
│   │   │       ├── __init__.py
│   │   │       ├── auth.py
│   │   │       ├── clients.py
│   │   │       ├── dashboard.py
│   │   │       ├── developments.py
│   │   │       ├── lots.py
│   │   │       ├── roles.py
│   │   │       ├── router.py
│   │   │       └── users.py
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py
│   │   │   ├── database.py
│   │   │   ├── permissions.py
│   │   │   └── security.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── crm.py
│   │   │   ├── mixins.py
│   │   │   ├── rbac.py
│   │   │   ├── real_estate.py
│   │   │   ├── user.py
│   │   │   └── workflow.py
│   │   ├── modules/
│   │   │   ├── crm/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── constants.py
│   │   │   │   ├── api/
│   │   │   │   │   ├── __init__.py
│   │   │   │   │   ├── agenda.py
│   │   │   │   │   ├── contacts.py
│   │   │   │   │   ├── follow_ups.py
│   │   │   │   │   ├── leads.py
│   │   │   │   │   ├── reminders.py
│   │   │   │   │   └── router.py
│   │   │   │   ├── schemas/
│   │   │   │   │   ├── __init__.py
│   │   │   │   │   ├── agenda.py
│   │   │   │   │   ├── contact.py
│   │   │   │   │   ├── follow_up.py
│   │   │   │   │   ├── lead.py
│   │   │   │   │   └── reminder.py
│   │   │   │   └── services/
│   │   │   │       ├── __init__.py
│   │   │   │       ├── agenda_service.py
│   │   │   │       ├── contact_service.py
│   │   │   │       ├── follow_up_service.py
│   │   │   │       ├── lead_service.py
│   │   │   │       └── reminder_service.py
│   │   │   └── workflow/
│   │   │       ├── __init__.py
│   │   │       ├── api/
│   │   │       │   ├── __init__.py
│   │   │       │   ├── errors.py
│   │   │       │   ├── instances.py
│   │   │       │   ├── router.py
│   │   │       │   └── sales.py
│   │   │       ├── application/
│   │   │       │   └── workflow_service.py
│   │   │       ├── definitions/
│   │   │       │   ├── registry.py
│   │   │       │   ├── sale_lot.py
│   │   │       │   └── sale_lot_states.py
│   │   │       ├── domain/
│   │   │       │   ├── events.py
│   │   │       │   ├── exceptions.py
│   │   │       │   ├── hooks.py
│   │   │       │   ├── ports.py
│   │   │       │   ├── state_machine.py
│   │   │       │   └── value_objects.py
│   │   │       ├── infrastructure/
│   │   │       │   ├── persistence.py
│   │   │       │   └── events/
│   │   │       │       └── notification_handlers.py
│   │   │       ├── integrations/
│   │   │       │   └── sale_lot.py
│   │   │       ├── rules/                    # (pasta legada, vazia)
│   │   │       ├── schemas/
│   │   │       │   ├── __init__.py
│   │   │       │   └── workflow.py
│   │   │       └── services/
│   │   │           ├── __init__.py
│   │   │           └── sale_workflow_service.py
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── auth.py
│   │   │   ├── client.py
│   │   │   ├── common.py
│   │   │   ├── dashboard.py
│   │   │   ├── development.py
│   │   │   ├── lot.py
│   │   │   ├── role.py
│   │   │   └── user.py
│   │   ├── scripts/
│   │   │   ├── __init__.py
│   │   │   ├── seed_admin.py
│   │   │   └── seed_rbac.py
│   │   └── services/
│   │       ├── __init__.py
│   │       ├── auth_service.py
│   │       ├── client_service.py
│   │       ├── dashboard_service.py
│   │       ├── development_service.py
│   │       ├── lot_service.py
│   │       ├── permission_service.py
│   │       ├── role_service.py
│   │       └── user_service.py
│   └── tests/
│       ├── __init__.py
│       ├── conftest.py
│       ├── test_health.py
│       └── test_workflow_state_machine.py
│
├── database/
│   └── init.sql
│
├── docker/
│   └── README.md
│
├── docs/
│   ├── API_STANDARDS.md
│   ├── ARCHITECTURE.md
│   ├── AUTH.md
│   ├── BUSINESS_RULES.md
│   ├── CHANGELOG.md
│   ├── DATABASE.md
│   ├── DESIGN_SYSTEM.md
│   ├── PRD.md
│   ├── ROADMAP.md
│   ├── SPRINT1.md
│   ├── UI_GUIDELINES.md
│   ├── VISION.md
│   ├── WORKFLOWS.md
│   └── reports/
│       ├── project-tree.md
│       ├── architecture-report.md
│       └── workflow-report.md
│
├── frontend/
│   ├── .dockerignore
│   ├── .env.example
│   ├── .prettierignore
│   ├── .prettierrc.json
│   ├── Dockerfile
│   ├── Dockerfile.prod
│   ├── eslint.config.js
│   ├── index.html
│   ├── nginx.conf
│   ├── package.json
│   ├── postcss.config.js
│   ├── tailwind.config.js
│   ├── tsconfig.json
│   ├── tsconfig.app.json
│   ├── tsconfig.node.json
│   ├── vite.config.ts
│   ├── vitest.config.ts
│   ├── public/
│   │   └── favicon.svg
│   └── src/
│       ├── App.tsx
│       ├── main.tsx
│       ├── index.css
│       ├── vite-env.d.ts
│       ├── components/
│       │   ├── auth/
│       │   │   └── Can.tsx
│       │   ├── charts/
│       │   │   ├── AreaChart.tsx
│       │   │   ├── BarChart.tsx
│       │   │   └── DonutChart.tsx
│       │   ├── common/
│       │   │   ├── Breadcrumb.tsx
│       │   │   ├── DataTable.tsx
│       │   │   ├── Logo.tsx
│       │   │   ├── PageHeader.tsx
│       │   │   ├── QuickActions.tsx
│       │   │   └── ThemeToggle.tsx
│       │   ├── crm/
│       │   │   ├── LeadCard.tsx
│       │   │   ├── LeadDetailSheet.tsx
│       │   │   └── PipelineBoard.tsx
│       │   ├── crud/
│       │   │   ├── RowActions.tsx
│       │   │   └── SearchInput.tsx
│       │   ├── dashboard/
│       │   │   └── StatCard.tsx
│       │   ├── feedback/
│       │   │   ├── LoadingScreen.tsx
│       │   │   └── Skeletons.tsx
│       │   ├── layout/
│       │   │   ├── AppLayout.tsx
│       │   │   ├── Navbar.tsx
│       │   │   ├── ProtectedShell.tsx
│       │   │   └── Sidebar.tsx
│       │   ├── providers/
│       │   │   ├── CommandMenuProvider.tsx
│       │   │   ├── ConfirmProvider.tsx
│       │   │   ├── KeyboardShortcutsProvider.tsx
│       │   │   └── QueryProvider.tsx
│       │   ├── ui/
│       │   │   ├── avatar.tsx
│       │   │   ├── badge.tsx
│       │   │   ├── button.tsx
│       │   │   ├── card.tsx
│       │   │   ├── checkbox.tsx
│       │   │   ├── command.tsx
│       │   │   ├── dialog.tsx
│       │   │   ├── dropdown-menu.tsx
│       │   │   ├── form.tsx
│       │   │   ├── input.tsx
│       │   │   ├── kbd.tsx
│       │   │   ├── label.tsx
│       │   │   ├── select.tsx
│       │   │   ├── separator.tsx
│       │   │   ├── skeleton.tsx
│       │   │   ├── sonner.tsx
│       │   │   ├── switch.tsx
│       │   │   ├── table.tsx
│       │   │   ├── textarea.tsx
│       │   │   ├── tooltip.tsx
│       │   │   └── typography.tsx
│       │   └── workflow/
│       │       ├── WorkflowPanel.tsx
│       │       └── WorkflowTimeline.tsx
│       ├── config/
│       │   └── navigation.ts
│       ├── contexts/
│       │   ├── AuthContext.tsx
│       │   ├── SidebarContext.tsx
│       │   └── ThemeContext.tsx
│       ├── hooks/
│       │   └── usePermission.ts
│       ├── lib/
│       │   ├── notify.ts
│       │   ├── utils.ts
│       │   └── utils.test.ts
│       ├── pages/
│       │   ├── ClientsPage.tsx
│       │   ├── DashboardPage.tsx
│       │   ├── DesignSystemPage.tsx
│       │   ├── DevelopmentsPage.tsx
│       │   ├── LoginPage.tsx
│       │   ├── LotsPage.tsx
│       │   ├── UsersPage.tsx
│       │   └── crm/
│       │       ├── AgendaPage.tsx
│       │       ├── LeadsPage.tsx
│       │       └── PipelinePage.tsx
│       ├── routes/
│       │   └── ProtectedRoute.tsx
│       ├── schemas/
│       │   └── loginSchema.ts
│       ├── services/
│       │   ├── api.ts
│       │   ├── auth.ts
│       │   ├── crm.ts
│       │   ├── resources.ts
│       │   └── workflow.ts
│       ├── test/
│       │   └── setup.ts
│       └── types/
│           ├── auth.ts
│           ├── client.ts
│           ├── common.ts
│           ├── crm.ts
│           ├── dashboard.ts
│           ├── development.ts
│           ├── lot.ts
│           └── workflow.ts
│
├── scripts/
│   └── .gitkeep
│
└── uploads/
    ├── .gitkeep
    ├── clientes/
    │   └── .gitkeep
    ├── contratos/
    │   └── .gitkeep
    ├── recibos/
    │   └── .gitkeep
    └── vila-cumbula/
        └── .gitkeep
```

---

## Resumo por área

| Área | Ficheiros (aprox.) | Descrição |
|------|---------------------|-----------|
| `backend/app/api/v1/` | 9 | Rotas HTTP legadas (auth, users, real estate, dashboard) |
| `backend/app/modules/crm/` | 22 | Módulo CRM comercial |
| `backend/app/modules/workflow/` | 22 | Workflow Engine (Clean Architecture) |
| `backend/app/models/` | 7 | Modelos ORM SQLAlchemy |
| `backend/app/services/` | 9 | Serviços de domínio legados |
| `backend/alembic/versions/` | 8 | Migrations de base de dados |
| `backend/tests/` | 4 | Testes automatizados (smoke) |
| `frontend/src/components/` | 48 | Componentes React (UI, CRM, workflow) |
| `frontend/src/pages/` | 10 | Páginas por rota |
| `frontend/src/services/` | 5 | Clientes HTTP |
| `docs/` | 13 + reports | Documentação do projecto |

---

## Notas

- Ficheiros `.env` existem localmente mas estão no `.gitignore` (não versionados).
- `node_modules/` e `package-lock.json` não estão presentes até `npm install`.
- A pasta `backend/app/modules/workflow/rules/` é legado da primeira implementação e está vazia.
