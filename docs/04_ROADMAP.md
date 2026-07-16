# 04 — Roadmap

FGLC RC1 release roadmap. **Architecture is frozen** — phases fix blockers and validate workflows, not redesign.

See also: `docs/00_PROJECT_VISION.md`, `docs/CHANGELOG.md`.

---

## RC1 phases

| Phase | Name | Status | Gate |
|-------|------|--------|------|
| **1** | Lot Sale (complete workflow) | **PASS** | `fglc_lot_sale_e2e.py` 36/36, `finance_task_workflow_gate.py` 10/10 |
| **2** | Sale Cancellation | **PASS** | `test_sale_cancellation_e2e.py` |
| **3** | Installment Module (unit tests) | **PASS** | `test_sale_payment_plan_flow.py`, `test_financial_engine.py` |
| **4** | Late Installments / Penalties | **PASS** | `test_penalty_calculation`, `test_amount_owed_with_penalty` |
| **5** | Installment Payments (production E2E) | **PASS** | `installment_payments_gate.py` 12/12, `test_installment_payments_e2e.py` |
| **6** | Financial Reports | **Pending** | Dashboard + finance report validation |
| **7** | Backup & Restore | **Pending** | DB backup/restore procedure |
| **8** | UAT (all roles) | **Pending** | Comercial, Caixa, Gerente, Admin walkthrough |
| **9** | RC1 Deployment Validation | **Pending** | Migrations, startup validation, smoke tests, blocker sweep |
| **10** | GO LIVE | **Pending** | Production checklist, operator docs |

**Current focus:** Phase 6.

---

## Phase details

### Phase 1 — Lot Sale ✓ PASS

Delivered:

- Lead → Completed workflow via `sale_lot` process.
- Sales → Finance Task → Cashier → Payment handoff (RC1 path).
- Entrada `due_date` sync fix (cashier queue delay penalty).
- RBAC separation: Comercial creates task, Caixa confirms.

### Phase 2 — Sale Cancellation ✓ PASS

Delivered:

- Full financial rollback on cancel (payments, receipts, contract, reservations).
- Gerente approval via Approval Engine.
- Converted reservation cancellation on sale cancel.
- Dashboard excludes cancelled contracts from KPIs.

### Phase 3 — Installment Module (unit tests) ✓ PASS

Delivered:

- Payment plan generation (1–6 installments).
- Partial and full installment payments.
- Receipt auto-issue on payment.
- `finance_tasks.confirm` RBAC regression fixed.

### Phase 4 — Late Installments / Penalties ✓ PASS

Delivered:

- 15% penalty on overdue installments.
- Allocation order: penalty → interest → principal.
- `FinanceCalculator.amount_owed()` includes penalty.

### Phase 5 — Installment Payments ✓ PASS

Delivered:

- Payment plan generation (1–6 installments) through `in_payment`.
- Partial and full installment payments by Caixa.
- Comercial blocked from registering installment payments (RBAC).
- Receipt issued per payment (entrada + installments).
- Workflow advances to `paid_off` when fully paid.
- Dashboard and finance KPIs update after payments.
- Audit trail for every payment registration.

Gate: `scripts/installment_payments_gate.py` (12 steps).

### Phase 6 — Financial Reports (Pending)

Scope:

- Commercial dashboard (`/api/v1/dashboard/stats`).
- Finance dashboard (`modules/finance/services/dashboard_service.py`).
- Verify KPI accuracy after payments, cancellations, reversals.

### Phase 7 — Backup & Restore (Pending)

Scope:

- PostgreSQL backup procedure.
- Restore validation on staging.
- Document RPO/RTO targets.

### Phase 8 — UAT (Pending)

Roles to validate:

| Role | Key flows |
|------|-----------|
| Comercial | Lead → reservation → handoff |
| Caixa | Finance task queue → confirm → installments |
| Gerente | Approvals (cancel, reverse) |
| Admin | Users, RBAC, company settings |

Script: `scripts/fglc_customer_module_walk.py`, `scripts/fglc_business_validation.py`.

### Phase 9 — RC1 Deployment Validation (Pending)

Scope:

- All migrations 001–033 apply cleanly.
- Startup validation suite (9 checks) passes.
- `rc1_lot_sale_gate.sh` and `installment_payments_gate.py` PASS.
- Health + OpenAPI surface verified.
- `SECRET_KEY` not default in production; CORS configured; no open critical bugs.

### Phase 10 — GO LIVE (Pending)

Scope:

- `docs/05_RELEASE.md` production checklist complete.
- Operator runbook.
- Demo seed disabled (`SEED_DEMO=false`).
- Monitoring and log access confirmed.

---

## Pre-RC1 foundation (completed)

Historical phases from `docs/ROADMAP.md` — all delivered before RC1 gate:

| Phase | Name | Status |
|-------|------|--------|
| 0 | Technical foundation (Docker, JWT, RBAC, migrations) | ✓ |
| 1 | Base real-estate ops (developments, clients, lots, users) | ✓ |
| 2 | CRM + workflow commercial | ✓ |
| 3 | Finance module (engine, receivables, penalties) | ✓ |
| 4 | GIS (Vila Cumbula map, import) | ✓ |
| — | Zentra tenancy (migrations 029–031) | ✓ |
| — | Approval engine (migrations 025–026) | ✓ |
| — | User access management (migration 024) | ✓ |
| — | Company configuration (migration 027) | ✓ |
| — | Notifications (migration 032) | ✓ |
| — | Finance tasks (migration 033) | ✓ |

---

## Post-RC1 (not started)

Documented in `docs/ZENTRA_PLATFORM.md` and legacy `docs/ROADMAP.md`:

- Multi-tenant SaaS packaging
- Subdomain tenant resolution
- Client portal
- DUAT workflow
- Cash register module
- Email/WhatsApp notification delivery
- Price change history

**Rule:** Post-RC1 work must not break RC1 PASS phases.
