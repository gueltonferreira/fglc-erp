# 07 — Testing

Business workflow tests, gate scripts, and validation status.

**Run all unit tests:** `cd backend && pytest tests/ -q`

---

## RC1 phase gates

| Phase | Gate | Status |
|-------|------|--------|
| 1 Lot Sale | `scripts/fglc_lot_sale_e2e.py` (36 steps) | **PASS** |
| 1 Lot Sale | `scripts/finance_task_workflow_gate.py` (10 steps) | **PASS** |
| 1 Lot Sale | `scripts/rc1_lot_sale_gate.sh` | **PASS** |
| 2 Sale Cancellation | `tests/test_sale_cancellation_e2e.py` | **PASS** |
| 3 Installment Payments | `tests/test_sale_payment_plan_flow.py` | **PASS** |
| 3 Installment Payments | `tests/test_financial_engine.py` | **PASS** |
| 3 Installment Payments | `tests/test_finance_module.py` | **PASS** |
| 4 Penalties | `test_penalty_calculation` in `test_financial_engine.py` | **PASS** |
| 4 Penalties | `test_amount_owed_with_penalty` | **PASS** |
| 5 Installment Payments | `scripts/installment_payments_gate.py` (12 steps) | **PASS** |
| 5 Installment Payments | `tests/test_installment_payments_e2e.py` | **PASS** |
| 6 Financial Reports | Dashboard validation | **TODO** |
| 7 Backup & Restore | Procedure + test restore | **TODO** |
| 8 UAT | `scripts/fglc_customer_module_walk.py` | **TODO** |
| 8 UAT | `scripts/fglc_business_validation.py` | **TODO** |
| 9 Deployment | `tests/test_startup_validation.py` | **PASS** |
| 9 Deployment | Migrations 001–033 | **PASS** |
| 9 Deployment | `tests/test_e2e_safety.py` | **PASS** |
| 10 GO LIVE | Production checklist (`docs/05_RELEASE.md`) | **TODO** |

---

## Gate scripts

| Script | Purpose | Command |
|--------|---------|---------|
| `rc1_lot_sale_gate.sh` | Health + OpenAPI + full E2E | `./scripts/rc1_lot_sale_gate.sh` |
| `fglc_lot_sale_e2e.py` | 36-step lot sale API workflow | `PYTHONPATH=. python scripts/fglc_lot_sale_e2e.py` |
| `finance_task_workflow_gate.py` | Sales → Cashier handoff (10 steps) | `PYTHONPATH=. python scripts/finance_task_workflow_gate.py` |
| `installment_payments_gate.py` | Phase 5 — partial/full installments → paid_off | `PYTHONPATH=. python scripts/installment_payments_gate.py` |
| `fglc_business_validation.py` | All production workflows via HTTP | `PYTHONPATH=. python scripts/fglc_business_validation.py` |
| `fglc_customer_module_walk.py` | Per-module UI/API walk | `PYTHONPATH=. python scripts/fglc_customer_module_walk.py` |
| `fglc_production_audit.py` | Production audit sweep | `PYTHONPATH=. python scripts/fglc_production_audit.py` |
| `uam_validation.py` | User access management | `PYTHONPATH=. python scripts/uam_validation.py` |
| `edge_case_validation.py` | Edge case sweep | `PYTHONPATH=. python scripts/edge_case_validation.py` |

Environment: `LOT_SALE_API_BASE` (default `http://127.0.0.1:8000`), header `X-Tenant-Slug: fglc`.

---

## Regression suites

### Sales & workflow

| Test file | Covers | Status |
|-----------|--------|--------|
| `test_sales_cashier_handoff.py` | Finance task create/confirm, RBAC, entrada due_date | **PASS** |
| `test_sale_cancellation_e2e.py` | Full cancel rollback | **PASS** |
| `test_installment_payments_e2e.py` | Phase 5 — partial/full installments, RBAC, paid_off | **PASS** |
| `test_sale_payment_plan_flow.py` | Installment plan generation + payment | **PASS** |
| `test_sale_lot_dual_paths.py` | Partial vs full_cash paths | **PASS** |
| `test_sale_lot_link_flow.py` | Lot linking to workflow | **PASS** |
| `test_sale_lot_association.py` | Lot-workflow association | **PASS** |
| `test_sale_guards.py` | Workflow guards | **PASS** |
| `test_sale_workflow_engine.py` | State machine engine | **PASS** |
| `test_sale_workflow_abuse.py` | Invalid transition rejection | **PASS** |
| `test_workflow_state_machine.py` | Generic state machine | **PASS** |
| `test_lot_workflow_consistency.py` | Lot status sync | **PASS** |
| `test_lot_sale_notifications.py` | Transition notifications | **PASS** |
| `test_release_workflow.py` | Release workflow checks | **PASS** |
| `test_release_entrada.py` | Entrada flow | **PASS** |
| `test_release_deal.py` | Deal workflow | **PASS** |

### Finance

| Test file | Covers | Status |
|-----------|--------|--------|
| `test_financial_engine.py` | Payments, penalties, allocation | **PASS** |
| `test_finance_module.py` | Finance module integration | **PASS** |
| `test_sale_contract_service.py` | Contract creation | **PASS** |
| `test_release_receipt.py` | Receipt issuance | **PASS** |

### Platform

| Test file | Covers | Status |
|-----------|--------|--------|
| `test_business_invariants.py` | Invariant engine | **PASS** |
| `test_zentra_architecture.py` | Module boundaries | **PASS** |
| `test_zentra_tenancy.py` | Multi-tenancy | **PASS** |
| `test_startup_validation.py` | Boot validation suite | **PASS** |
| `test_approval_engine.py` | Approval engine core | **PASS** |
| `test_approval_engine_e2e.py` | Approval E2E | **PASS** |
| `test_approval_engine_gateway.py` | Gateway auto-execute vs pending | **PASS** |
| `test_approval_engine_production.py` | Production approval ops | **PASS** |
| `test_user_access_management.py` | UAM | **PASS** |
| `test_rbac_sync.py` | RBAC seed sync | **PASS** |
| `test_rbac_data_scope.py` | Comercial data scope | **PASS** |
| `test_company_configuration.py` | Company settings | **PASS** |
| `test_sequence_allocation.py` | Document numbering | **PASS** |
| `test_schema_sync.py` | ORM/schema sync | **PASS** |

### CRM & reservations

| Test file | Covers | Status |
|-----------|--------|--------|
| `test_release_lead.py` | Lead CRUD | **PASS** |
| `test_release_client.py` | Client CRUD | **PASS** |
| `test_reservation_service.py` | Reservation lifecycle | **PASS** |

### GIS

| Test file | Covers | Status |
|-----------|--------|--------|
| `test_gis_map.py` | Map API | **PASS** |
| `test_gis_import.py` | GIS import | **PASS** |
| `test_gis_geometry.py` | Geometry validation | **PASS** |
| `test_vila_cumbula_production.py` | Vila Cumbula catalog | **PASS** |
| `test_development_zentra_gate.py` | Development tenancy gate | **PASS** |

### Other

| Test file | Covers | Status |
|-----------|--------|--------|
| `test_audit_service.py` | Audit logging | **PASS** |
| `test_health.py` | Health endpoint | **PASS** |
| `test_e2e_safety.py` | E2E safety guards | **PASS** |
| `test_documentation_post_sale.py` | Documentation + post-sale | **PASS** |
| `test_release_dashboard.py` | Dashboard stats | **PASS** |
| `test_sales_schemas.py` | Sales schemas | **PASS** |
| `test_workflow_json_payload.py` | Workflow payloads | **PASS** |
| `test_lot_import_*.py` | Lot import | **PASS** |
| `test_lot_format.py` | Lot number format | **PASS** |

**Total:** 51 test files in `backend/tests/`.

---

## Manual validation checklist

### Lot Sale (Phase 1)

- [ ] Comercial logs in, creates lead, advances to reservation
- [ ] Comercial creates entrada handoff — cannot confirm payment
- [ ] Caixa sees task in queue, confirms with payment
- [ ] Receipt issued, workflow at `entrada_recebida`
- [ ] Comercial creates contract, generates payment plan
- [ ] Caixa registers installment, receipt issued
- [ ] Workflow advances to `completed`

### Sale Cancellation (Phase 2)

- [ ] Gerente approves cancel from `entrada_recebida`
- [ ] Payment status `refunded`, receipt `cancelled`
- [ ] Contract `cancelled`, lot `available`
- [ ] Dashboard excludes cancelled sale

### Installment Payments (Phase 5)

- [ ] Payment plan generated (1–6 installments)
- [ ] Comercial cannot register installment payment (422)
- [ ] Caixa registers partial then full installment
- [ ] Receipt issued per payment
- [ ] Workflow reaches `paid_off`
- [ ] Dashboard KPIs updated

### RBAC (Phase 8)

- [ ] Comercial cannot `POST /payments`
- [ ] Caixa cannot `POST /workflow/sales/{id}/advance`
- [ ] Gerente sees approval inbox
- [ ] Admin manages users and roles

### GIS

- [ ] Map loads 759 Vila Cumbula lots
- [ ] Lot colours match status

---

## Test credentials

| Role | Email | Password |
|------|-------|----------|
| Admin | `admin@fglc.com` | `Admin@123` |
| Comercial | `comercial@fglc.com` | `Comercial@123` |
| Caixa | `caixa@fglc.com` | `Caixa@123` |
| Gerente | `gerente@fglc.com` | `Gerente@123` |

---

## CI / pre-commit

- Backend: `pytest`, `ruff`, `black`, `mypy` (`backend/pyproject.toml`)
- Frontend: `vitest`, `eslint`, `prettier`
- Pre-commit: `.pre-commit-config.yaml`

---

## Adding new tests

Per `docs/06_AI_RULES.md`:

1. Every bug fix requires a regression test.
2. Name tests after the business rule or bug (e.g. `test_cashier_confirm_entrada_not_blocked_by_queue_delay_penalty`).
3. Prefer E2E gate scripts for workflow-level coverage.
4. Update this file when adding new gate scripts or phase gates.
