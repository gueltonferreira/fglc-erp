# Changelog

Release history for Zentra Platform / FGLC ERP.

Format follows [Keep a Changelog](https://keepachangelog.com/). Numbered docs (`docs/00`–`07`) are the canonical knowledge base.

---

## [Unreleased] — FGLC RC1

### RC1 Phases

| Phase | Name | Status |
|-------|------|--------|
| 1 | Lot Sale (complete workflow) | **PASS** |
| 2 | Sale Cancellation | **PASS** |
| 3 | Installment Payments | **PASS** |
| 4 | Late Installments / Penalties | **PASS** |
| 5 | Installment Payments (production E2E) | **PASS** |
| 6 | Financial Reports | **PASS** |
| 7 | Backup & Restore | Pending |
| 8 | UAT (all roles) | Pending |
| 9 | RC1 Deployment Validation | Pending |
| 10 | GO LIVE | Pending |

### Added (RC1)

- **Production backup & restore (Phase 7)** — `scripts/backup/` manual/daily backup, restore with validation, manifest checksums, and `tests/test_backup_restore.py` round-trip regression. See `docs/backup.md`.
- **Authentication readiness** — startup validation verifies seeded admin user, password hash, and JWT generation; `/health` includes `auth.ready`; regression tests in `test_auth_readiness.py`.
- **Financial reports (Phase 6)** — `/api/v1/finance/reports/*` (cash, revenue, installments, penalties, sales breakdowns, contract status, cashier reconciliation) with JSON/XLSX/PDF export, RBAC, tenant isolation, and audit.
- **Permanent knowledge base** (`docs/00`–`07`, `CHANGELOG.md`) — self-documenting repository for AI agents.
- **Finance Task module** (migration 033) — Sales → Cashier handoff for entrada payments.
- **Sale cancellation rollback** — reverse payments, cancel receipts/contracts/reservations, free lot.
- **Entrada due_date sync** — prevents false overdue penalty on cashier queue delay.
- **Business Invariant Engine** (`app/platform/invariants/`) — 15 registered operations.
- **Startup validation suite** — 10 checks abort boot on failure (includes authentication readiness).
- **Zentra tenancy** (migrations 029–031) — per-tenant uniqueness, tenant middleware.
- **Approval Engine** (migrations 025–026) — gateway, handlers, Gerente inbox.
- **User Access Management** (migration 024).
- **Company configuration** (migration 027).
- **Notifications** (migration 032) — in-app dispatcher.
- Gate scripts: `fglc_lot_sale_e2e.py`, `finance_task_workflow_gate.py`, `rc1_lot_sale_gate.sh`.

### Added (RC1 Phase 5)

- **`installment_payments_gate.py`** — 12-step production gate for installment payments.
- **`test_installment_payments_e2e.py`** — partial payment, Caixa RBAC, paid_off regression.

### Fixed (RC1)

- **Login regression (dev)** — frontend Vite proxy returned HTTP 500 when the backend was not listening on `:8000`; native dev with `DATABASE_URL` host `db` also breaks outside Docker. Startup now validates admin credentials/JWT, `/health` exposes `auth.ready`, and native `DATABASE_URL=...@db:...` fails fast with a clear message.
- Cashier confirm blocked by entrada penalty when confirming next day (Phase 1).
- Sale cancel did not reverse paid payments or cancel receipts (Phase 2).
- Converted reservations not cancelled on sale cancel from `entrada_recebida+` (Phase 2).
- `test_sale_lot_dual_paths` missing `finance_tasks.confirm` in test permissions (Phase 3).
- Dashboard KPIs included cancelled contracts (Phase 2).

### Tests added (RC1)

- `test_sales_cashier_handoff.py` — finance task handoff + RBAC.
- `test_sale_cancellation_e2e.py` — full cancel rollback.
- `test_business_invariants.py` — invariant engine.
- `test_startup_validation.py` — boot validation.
- `test_zentra_architecture.py`, `test_zentra_tenancy.py` — platform boundaries.
- `test_approval_engine*.py` — approval engine suite.
- `test_user_access_management.py`, `test_rbac_data_scope.py`.
- `test_company_configuration.py`, `test_lot_workflow_consistency.py`.

---

## [1.0.0-beta] — 2026-07-11

### Added

- Release notes: `docs/RELEASE_NOTES_v1.0.0-beta.md`.
- Beta consolidation: CRM, workflow, sales, reservations, contracts, payments, receipts, finance, documentation, post-sale, GIS.

See release notes for full feature list, architecture, limitations, and known bugs.

---

## [0.4.0] — FEATURE-001 Venda Completa de Lote

### Added

- Sales module (`app/modules/sales/`) — `/api/v1/sales`.
- Contract creation: cash and installment (1–6 months).
- Automatic payment plan and receipt generation (`RC-{year}-{seq}`).
- Financial guards on workflow transitions.
- Migration 009: `contracts.workflow_instance_id`, `contracts.sale_modality`.
- UI: `/sales`, `/sales/:id`.
- Tests: `test_sale_contract_service.py`, `test_sale_guards.py`.

### Changed

- `workflow_type` `sale` → `sale_lot` (alias kept).
- `down_payment_paid` → `entrada_recebida`.
- Terminal flow: `duat_issued` → `completed`.

---

## [0.3.0] — CRM Comercial

### Added

- CRM module: leads, contacts, follow-ups, agenda, reminders.
- Migration 006: CRM tables.
- API `/api/v1/crm/*`.
- Pipeline Kanban, lead → client conversion.

---

## [0.2.0] — Workflow Engine

### Added

- Generic Workflow Engine (`app/modules/workflow/`).
- `sale_lot` process with 14 states.
- API `/api/v1/workflow/sales/*`.
- Migration 008: `workflow_transition_documents`, `workflow_event_log`.
- UI: `WorkflowPanel`, `WorkflowTimeline`.

---

## [0.1.0] — Foundation

### Added

- Docker Compose (db, backend, frontend).
- JWT authentication, RBAC (roles, permissions, seed).
- CRUD: developments, clients, lots, users.
- Migrations 001–005.
- Design system and base layout.
- Vila Cumbula seed data.

---

## Migration history (summary)

| Range | Feature |
|-------|---------|
| 001–005 | Foundation tables |
| 006 | CRM |
| 007–008 | Workflow engine |
| 009 | Sales/contracts integration |
| 010–023 | Finance, GIS, documentation, incremental |
| 024 | User access management |
| 025–026 | Approval engine |
| 027 | Company configuration |
| 028 | Company country widen |
| 029 | Zentra tenancy |
| 030 | Development Zentra gate |
| 031 | Drop legacy global uniques |
| 032 | Notifications |
| 033 | Finance tasks |

---

## Version alignment

| Version | Milestone |
|---------|-----------|
| 0.1.0 | Foundation |
| 0.2.0 | Workflow Engine |
| 0.3.0 | CRM |
| 0.4.0 | FEATURE-001 Sales |
| 1.0.0-beta | Beta consolidation |
| 1.0.0-rc1 | FGLC RC1 (in progress) |
| 1.0.0 | FGLC GO LIVE (target) |
