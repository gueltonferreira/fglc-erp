# 02 — Business Rules

Permanent business rules enforced by code, tests, and the Business Invariant Engine.

**Sources:** `docs/BUSINESS_RULES.md`, `backend/app/platform/invariants/`, workflow guards, RBAC, finance services.

---

## Rule categories

| Prefix | Domain |
|--------|--------|
| RN-LOT | Lots |
| RN-RES | Reservations |
| RN-CON | Contracts |
| RN-PAG | Payments |
| RN-REC | Receipts |
| RN-WF | Workflow |
| RN-RBAC | Access control |
| RN-AUD | Audit |
| INV | Business Invariant (engine) |

---

## Platform rules (non-negotiable)

| Rule | Enforcement |
|------|-------------|
| Never bypass RBAC | `require_permission()` on every API; `test_rbac_*` |
| Never bypass Business Invariants | `InvariantEngine.assert_operation()` before mutations |
| Every financial action creates audit | `AuditService.log()` in payment, receipt, reversal, finance_task |
| Every workflow transition is validated | State machine + guards + `assert_sale_advance` |
| Every rollback is audited | `payment.reverse`, `receipt.cancel`, `contract.cancel` |
| Every payment updates dashboards | `DashboardService` excludes cancelled; KPIs refresh on payment |
| Comercial cannot register payments | RBAC: `payments.create` not in Comercial role |
| Caixa cannot advance commercial workflow | RBAC: `workflow.sales.transition` not in Caixa role |

---

## Lot rules (RN-LOT)

| Rule | Code |
|------|------|
| Never sell a reserved lot to another client | `assert_lot_reservable`, `SaleLotLotAvailabilityGuard` |
| A lot links to at most one active sale workflow | `assert_lot_linkable_to_sale` (`sale.lot_active_workflow`) |
| Never start sale on sold lot | `assert_lot_not_sold_for_new_sale` |
| Sold lot must have contract | `assert_sold_lot_has_contract`, `assert_mark_sold_preconditions` |
| Available lot cannot have active reservation | `assert_no_available_with_active_reservation` |
| Available lot cannot have active contract | `assert_no_available_with_active_contract` |
| Available lot cannot have completed sale | `assert_no_available_with_completed_sale` |
| Sold lot cannot have active reservation | `assert_sold_lot_has_no_active_reservation` |

**Lot status mapping** (`SaleLotLotSyncEffect`):

| Workflow state | Lot status |
|----------------|------------|
| `reservation` | `reserved` |
| `entrada_recebida`, `contract_signed`, `payment_plan`, `in_payment` | `in_payment` |
| `paid_off`, `lot_delivered`, `documentation`, `completed` | `sold` |
| `cancelled` (from locking states) | `available` |

---

## Reservation rules (RN-RES)

| Rule | Detail |
|------|--------|
| RN-RES-01 | Only `available` or `reserved` lots can be reserved |
| RN-RES-02 | One active reservation per lot |
| RN-RES-03 | Reservation requires active client |
| RN-RES-04 | Expired reservation frees lot automatically |
| RN-RES-05 | Conversion sets lot to `in_payment`, reservation `converted` |
| RN-RES-06 | Cancellation frees lot, status `cancelled`, audited |
| RN-RES-07 | Sale cancel from `entrada_recebida+` also cancels `converted` reservations |

---

## Contract rules (RN-CON)

| Rule | Detail |
|------|--------|
| RN-CON-01 | Modalities: `cash`, `reservation`, `installment` |
| RN-CON-02 | Lot must be `available` or `reserved` for same client; client active |
| RN-CON-03 | Cash: single payment, immediate due; paid → lot `sold` |
| RN-CON-04 | Installment: entrada > 0; max 6 monthly installments |
| RN-CON-05 | `valor_prestacao = saldo / n`; last installment absorbs rounding |
| RN-CON-06 | Unique contract number `CT-{year}-{seq}` |
| RN-CON-07 | Cancel requires Gerente/Admin approval; pending payments cancelled |
| RN-CON-08 | Signed contract values are immutable |
| **Never create contract before confirmed entrada payment** | Workflow guard: `entrada_recebida` requires paid entrada; RC1 path via Finance Task confirm |

---

## Payment rules (RN-PAG)

| Rule | Detail |
|------|--------|
| RN-PAG-01 | Every payment linked to contract (+ installment when applicable) |
| RN-PAG-02 | Amount > 0; cannot exceed balance without explicit overpayment flag |
| RN-PAG-03 | **15% penalty** on overdue installment principal |
| RN-PAG-04 | **Never generate receipt without payment** (`assert_receipt_issue`) |
| RN-PAG-05 | Contract paid off when `sum(paid) >= total + penalties` |
| RN-PAG-06 | Reversal requires Gerente approval (`payment.reverse` operation) |
| INV | Cannot pay `paid`, `cancelled`, or `refunded` installments |
| INV | Cumulative payments cannot exceed contract value (+0.05 tolerance) |
| INV | Payment requires active contract and existing client |
| INV | Negative amounts rejected |

**Allocation order** (`FinancialEngine`): penalty → interest → principal.

**Entrada due_date sync:** When finance task enters cashier queue, entrada `due_date` syncs to today — prevents false overdue penalty on next-day cashier confirm.

---

## Receipt rules (RN-REC)

| Rule | Detail |
|------|--------|
| RN-REC-01 | Receipt issued only after payment registration |
| RN-REC-02 | Unique receipt number `RC-{year}-{seq}` |
| RN-REC-03 | Cancel requires approval (`receipt.cancel`) |
| INV | Receipt requires existing payment (`RECEIPT + PAYMENT DOES NOT EXIST`) |

---

## Workflow rules (RN-WF)

| Rule | Detail |
|------|--------|
| RN-WF-01 | Only sequential advance on main path (no regression) |
| RN-WF-02 | Invalid transitions return HTTP 422 |
| RN-WF-03 | Cancel requires observations (min length) |
| RN-WF-04 | Lot required before `reservation` |
| RN-WF-05 | Client required; lead auto-converts when qualified |
| RN-WF-06 | Financial states require `workflow.sales.transition.financial` |
| RN-WF-07 | Sale cancel from any non-terminal state → approval → full rollback |
| RN-WF-08 | Two payment paths: `partial` (installment) and `full_cash` (à vista) |

**Sale cancel rollback** (RC1):

1. Cancel pending finance tasks.
2. Reverse paid payments (refund status).
3. Cancel receipts.
4. Cancel contract + receivables.
5. Cancel active/converted reservations.
6. Lot → `available`.
7. Workflow → `cancelled`.

---

## Finance Task rules

| Rule | Detail |
|------|--------|
| FT-01 | Comercial creates handoff at `reservation` (`entrada-handoff`) |
| FT-02 | Only Caixa confirms (`finance_tasks.confirm`) |
| FT-03 | Confirm registers payment, issues receipt, advances to `entrada_recebida` |
| FT-04 | One pending entrada task per workflow |
| FT-05 | Cancelled sale cancels pending tasks |
| FT-06 | Task number `ENT-{year}-{seq}` |

---

## Approval rules

| Operation | Default policy |
|-----------|----------------|
| `sale.cancel` | Requires Gerente approval |
| `payment.reverse` | Requires Gerente approval |
| `receipt.cancel` | Requires Gerente approval |
| `contract.cancel` | Requires Gerente approval |
| `reservation.cancel` | Requires Gerente approval |
| `price.change` | Requires Gerente approval |
| `discount.apply` | Requires Gerente approval |
| `payment.register` | Auto-execute (Caixa) |
| `development.create` | Requires Admin approval |

INV: `assert_approval_decide` — only assigned approver can decide.

---

## RBAC rules (RN-RBAC)

| Rule | Detail |
|------|--------|
| RN-RBAC-01 | Every API endpoint requires authentication (except `/health`, login) |
| RN-RBAC-02 | Permission check before business logic |
| RN-RBAC-03 | Comercial data scope: own leads/clients only (`data_scope.py`) |
| RN-RBAC-04 | Platform APIs blocked for customer users |
| RN-RBAC-05 | Cross-tenant token rejected |

---

## Audit rules (RN-AUD)

| Rule | Detail |
|------|--------|
| RN-AUD-01 | All CRUD on sensitive entities logged |
| RN-AUD-02 | Invariant violations logged independently (`invariant.violation`) — survives rollback |
| RN-AUD-03 | Approval decisions logged with actor, reason, payload |
| RN-AUD-04 | Workflow transitions logged in event log + audit |

---

## Business Invariant operations

Registered in `platform/invariants/registry.py`:

```text
lot.reserve              → assert_lot_reservable
lot.link_sale            → assert_lot_linkable_to_sale
lot.mark_sold            → assert_mark_sold_preconditions, assert_sold_lot_has_no_active_reservation
reservation.create       → assert_reservation_create
reservation.cancel       → assert_reservation_cancel
sale.start               → assert_sale_start
sale.advance             → assert_sale_advance
contract.create          → assert_contract_create
contract.activate        → assert_contract_parties
contract.cancel          → assert_contract_parties
payment.register         → assert_payment_register
payment.reverse          → assert_payment_reverse
receipt.issue            → assert_receipt_issue
receipt.cancel           → assert_receipt_cancel
approval.decide          → assert_approval_decide
```

Tests: `backend/tests/test_business_invariants.py`.

---

## Company / finance configuration

From `CompanySettingsService` (tenant-scoped):

- Default penalty rate: 15%
- Default interest rate: configurable
- NUIT, banking details for receipts
- Currency: Metical (Mt)

---

## GIS rules

| Rule | Detail |
|------|--------|
| GIS-01 | Lot map colour reflects `lots.status` |
| GIS-02 | Import validates geometry and lot codes |
| GIS-03 | Vila Cumbula catalog: 759 lots, deterministic sync |

---

## Out of scope for RC1 (documented, not enforced)

- Portal do cliente
- DUAT workflow as separate process
- Cash register open/close module
- Email/WhatsApp notification delivery (stubs only)
- Price change history (RN-LOT-03 partial)

See `docs/04_ROADMAP.md` for future phases.
