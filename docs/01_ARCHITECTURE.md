# 01 — Architecture

Source of truth: `backend/app/` layout, `docs/ZENTRA_PLATFORM.md`, `backend/tests/test_zentra_architecture.py`.

---

## Layer model

```text
Platform (Zentra Core)
    ↓
Company (Tenant)
    ↓
Users (RBAC)
    ↓
Business Modules (Vertical)
    ↓
Workflow Engine
    ↓
Finance
    ↓
Audit
    ↓
Reports / Dashboards
```

### Platform (`app/platform/`, `app/core/`)

| Component | Path | Responsibility |
|-----------|------|----------------|
| Boot | `platform/boot.py` | Migrations, tenant, handlers, hooks, startup validation |
| Tenancy | `platform/tenancy/` | `TenantContextMiddleware`, `apply_tenant_filter()` |
| Registry | `platform/registry.py` | Active client pack (`settings.client_id`) |
| Plugins | `platform/plugins.py` | `ExtensionPoint` hooks (startup, branding, routes) |
| Boundaries | `platform/boundaries.py` | Core vs vertical vs client module classification |
| Invariants | `platform/invariants/` | Business Invariant Engine |
| Public API | `platform/api/router.py` | `/api/v1/platform/info`, branding, tenant resolve |

### Company / Tenant

- Table `tenants` (`slug`, `client_pack`, `config`).
- Bootstrap tenant: slug `fglc`, UUID `a0000000-0000-4000-8000-0000000000f1`.
- JWT includes `tenant_id` (+ optional `tenant_slug`).
- Resolution order: `X-Tenant-Slug` → `X-Tenant-Id` → `?tenant=` → `default_tenant_slug`.

### Users & RBAC

- Roles: `platform_admin`, `administrador`, `diretor`, `gerente`, `comercial`, `financeiro`, `juridico`, `caixa`.
- Permissions catalog: `backend/app/core/permissions.py`.
- Sync: `backend/app/core/rbac_sync.py` + `app/scripts/seed_rbac.py`.
- Data scope: `backend/app/core/data_scope.py` — Comercial sees own portfolio only.

### Business Modules (`app/modules/`)

| Module | Purpose |
|--------|---------|
| `crm` | Leads, contacts, agenda, pipeline |
| `workflow` | Generic workflow engine + `sale_lot` process |
| `sales` | Contracts, payments, receipts (via finance helpers) |
| `finance` | Financial engine, receivables, penalties, interest |
| `finance_tasks` | Sales → Cashier handoff |
| `reservations` | Reservation entity sync with workflow |
| `contracts` | Contract API facade |
| `receipts` | Receipt service |
| `gis` | Map, dossier, import |
| `documentation` | Sale documentation uploads |
| `post_sale` | Post-sale services |
| `approvals` | Approval engine + gateway |
| `company` | Company settings (NUIT, banking, finance defaults) |
| `notifications` | In-app notification dispatcher |
| `deals` | Deal workflow hub UI backing |

### Workflow Engine

Clean Architecture layout:

```text
domain/          — state machine, events, ports, sale_lot_paths
application/     — WorkflowApplicationService
infrastructure/  — persistence, audit, event log, notifications
definitions/     — sale_lot states, registry
integrations/    — guards + effects (sale_lot.py)
services/        — SaleWorkflowEngine, SaleWorkflowService
api/             — /api/v1/workflow/sales/*
```

Primary process: **`sale_lot`** (alias `sale` redirects).

### Finance

- `FinancialEngine` — payment registration, allocation (penalty → interest → principal).
- `InterestEngine` — overdue penalty (default 15%) and interest accrual.
- `ReceivableService` — open obligations / cobranças.
- `ReversalService` — payment reversal + receipt cancel.
- `FinanceTaskService` — entrada/quitação cashier queue.

### Audit

- Write: `AuditService.log()` → `audit_logs` table.
- Read: `AuditQueryService` → `GET /api/v1/audit`.
- Invariant violations: `platform/invariants/audit.py` (separate commit on failure).

### Reports / Dashboards

- Commercial: `DashboardService` → `GET /api/v1/dashboard/stats`.
- Finance: `modules/finance/services/dashboard_service.py`.
- GIS map status syncs with lot workflow state.

---

## Multi-tenancy

1. Every request resolves a `TenantContext` via middleware.
2. Core entities carry `tenant_id` where scoped (users, developments, clients, company_settings).
3. Uniqueness constraints are **per tenant** (email, development code, client number).
4. Auth rejects cross-tenant tokens.
5. Customer users cannot access platform APIs (`platform/customer_guard.py`).

---

## RBAC

Permission groups (see `permissions.py`):

| Area | Key permissions |
|------|-----------------|
| Workflow sales | `workflow.sales.view`, `.transition`, `.transition.financial`, `.cancel` |
| Finance tasks | `finance_tasks.view`, `.create` (Comercial), `.confirm` (Caixa) |
| Payments | `payments.create` (Caixa/Financeiro — **not** Comercial) |
| Approvals | `approvals.view`, `.decide`, `.request` |
| Audit | `audit.view` |

**Critical RC1 separation:**

| Role | Can create finance task | Can confirm payment | Can register payment |
|------|------------------------|---------------------|----------------------|
| Comercial | ✓ | ✗ | ✗ |
| Caixa | ✗ | ✓ | ✓ |
| Gerente | — | approves cancellations | approves reversals |

---

## Business Invariants

Engine: `InvariantEngine.assert_operation()` (`platform/invariants/engine.py`).

Operations (`platform/invariants/operations.py`):

```text
lot.reserve, lot.link_sale, lot.mark_sold
reservation.create, reservation.cancel
sale.start, sale.advance
contract.create, contract.activate, contract.cancel
payment.register, payment.reverse
receipt.issue, receipt.cancel
approval.decide
```

On failure: audit log + `BusinessInvariantError`. Callers use `run_or_workflow()` compat layer.

Checks live in `platform/invariants/checks/` (lots, sales, contracts, payments, receipts, reservations, approvals).

---

## Approval Engine

Location: `app/modules/approvals/`.

Flow:

```text
API action
    ↓
ApprovalGateway.submit(operation_code, subject, payload)
    ↓
Policy match? ──no──► AUTO_EXECUTED (caller runs immediately)
    │
   yes
    ↓
PENDING → Gerente decides → Handler executes
```

Key operation codes: `sale.cancel`, `payment.reverse`, `receipt.cancel`, `contract.cancel`, `reservation.cancel`, `price.change`, `discount.apply`, `development.create`.

Handlers registered in `approvals/services/handlers.py` via `register_approval_handlers()` at boot.

---

## Workflow Engine (`sale_lot`)

States (`definitions/sale_lot_states.py`):

```text
lead → visit_scheduled → visit_completed → qualified → reservation
    → entrada_recebida → contract_signed → payment_plan → in_payment
    → paid_off → lot_delivered → documentation → completed
```

Terminal: `completed`, `cancelled`.

Payment paths (`domain/sale_lot_paths.py`):

| Path | Flow |
|------|------|
| `partial` | Standard installment: via `entrada_recebida` → `payment_plan` → `in_payment` |
| `full_cash` | `reservation` → `paid_off` → `contract_signed` (skips partial-only states) |

Guards and effects: `integrations/sale_lot.py`, `integrations/sale_lot_path_guard.py`.

Advance API: `POST /api/v1/workflow/sales/{id}/advance` (commercial steps).
Cancel API: `POST /api/v1/workflow/sales/{id}/transition` with `to_state: "cancelled"`.

---

## Finance Task (Sales → Cashier handoff)

RC1 mandatory path for entrada at `reservation`:

```text
Comercial: POST /workflow/sales/{id}/entrada-handoff
    → creates FinanceTask (ENT-{year}-{seq}), status pending
    ↓
Caixa: GET /finance-tasks (queue)
    → POST /finance-tasks/{id}/confirm (with PaymentRegister)
    → registers payment, issues receipt, advances to entrada_recebida
    → notifies Comercial
```

Task model: `models/finance_task.py`. Service: `modules/finance_tasks/services.py`.

Entrada `due_date` is synced to today when task enters cashier queue (prevents false overdue penalties).

---

## Audit

Every significant action writes to `audit_logs`:

| Action examples | Entity |
|-----------------|--------|
| `finance_task.create`, `finance_task.confirm`, `finance_task.cancel` | finance_task |
| `payment.pay`, `payment.reverse` | payment |
| `receipt.issue`, `receipt.cancel` | receipt |
| `contract.cancel` | contract |
| `workflow.transition` | workflow_instance |
| `invariant.violation` | business_invariant |

---

## Notifications

Dispatcher: `modules/notifications/dispatcher.py`.

Channels: `in_app` (persisted), `email` / `whatsapp` (log-only stubs).

Workflow transitions notify actor + deal owner (`workflow/infrastructure/events/notification_handlers.py`).

Finance task completion notifies salesperson: *"Entrada confirmada pelo Caixa"*.

API: `GET /api/v1/notifications` (requires `notifications.view`).

---

## Boot sequence

`bootstrap_platform()` (`platform/boot.py`):

1. `ensure_database_ready()` — Alembic + ORM verify
2. `ensure_default_tenant()`
3. `register_approval_handlers()`
4. `startup_early` extension hooks (FGLC: Vila Cumbula GIS)
5. Seed approval catalog + company settings
6. `startup` extension hooks
7. `run_startup_validation_suite()` — **abort on any failure**

---

## Deployment topology

```text
docker-compose.yml
├── db          (PostgreSQL 16)
├── backend     (uvicorn, port 8000)
└── frontend    (Vite, port 5173)

Production: docker-compose.prod.yml + Nginx (port 80)
```

Entrypoint (`backend/scripts/entrypoint.sh`): migrations → RBAC seed → Vila Cumbula sync → optional demo seed → uvicorn.

Migrations: `backend/alembic/versions/` (001–033 as of RC1).
