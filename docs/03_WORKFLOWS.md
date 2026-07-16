# 03 — Workflows

Complete business workflows as implemented in code.

**Sources:** `backend/app/modules/workflow/`, `finance_tasks/`, `approvals/`, `docs/WORKFLOWS.md`.

---

## Workflow engine overview

| Process | Code | Status |
|---------|------|--------|
| `sale_lot` | Venda de Lote | **Production** |
| `sale` | Alias → `sale_lot` | Redirect |

API base: `/api/v1/workflow/sales/`

Key endpoints:

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/start` | Start sale from lead |
| POST | `/{id}/advance` | Commercial advance |
| POST | `/{id}/transition` | Explicit transition (incl. cancel) |
| POST | `/{id}/entrada-handoff` | Comercial → Caixa handoff |
| GET | `/{id}` | Instance detail |

---

## Primary flow: Lot Sale (installment path)

```mermaid
flowchart TD
    A[Lead] --> B[Visit Scheduled]
    B --> C[Visit Completed]
    C --> D[Qualified]
    D --> E[Reservation]
    E --> F[Finance Task]
    F --> G[Cashier Confirm]
    G --> H[Entrada Recebida]
    H --> I[Contract Signed]
    I --> J[Payment Plan]
    J --> K[In Payment]
    K --> L[Paid Off]
    L --> M[Lot Delivered]
    M --> N[Documentation]
    N --> O[Completed]
```

### Step-by-step

| # | State | Actor | Action | Preconditions |
|---|-------|-------|--------|---------------|
| 1 | `lead` | Comercial | Start workflow from lead | Lead exists |
| 2 | `visit_scheduled` | Comercial | Advance | — |
| 3 | `visit_completed` | Comercial | Advance | — |
| 4 | `qualified` | Comercial | Advance + link lot | Lot `available` |
| 5 | `reservation` | Comercial | Reserve lot | Lot linked, client active |
| 6 | — | Comercial | `POST entrada-handoff` | Entrada amount set |
| 7 | — | Caixa | `POST finance-tasks/{id}/confirm` | Payment + receipt |
| 8 | `entrada_recebida` | System | Auto-advance after confirm | Entrada paid |
| 9 | `contract_signed` | Comercial/Finance | Create + sign contract | Contract service |
| 10 | `payment_plan` | System | Generate installments | Max 6 months |
| 11 | `in_payment` | Caixa | Register installment payments | `payments.create` |
| 12 | `paid_off` | System/Caixa | All installments paid | Balance = 0 |
| 13 | `lot_delivered` | Comercial | Confirm delivery | — |
| 14 | `documentation` | Comercial | Upload docs | `documentation` module |
| 15 | `completed` | Comercial | Final advance | Terminal |

### Finance Task sub-flow (RC1 mandatory at reservation)

```text
Comercial (reservation)
    │
    ▼
POST /workflow/sales/{id}/entrada-handoff
    │  creates FinanceTask ENT-{year}-{seq}, status=pending
    │  syncs entrada due_date to today
    ▼
Caixa queue: GET /finance-tasks?status=pending
    │
    ▼
POST /finance-tasks/{id}/confirm
    │  PaymentRegister → FinancialEngine
    │  Receipt issued
    │  Workflow → entrada_recebida
    │  Notification → Comercial
    ▼
Comercial continues → contract_signed
```

---

## Cash sale path (`full_cash`)

Skips partial-only states after reservation:

```text
reservation → paid_off → contract_signed → lot_delivered → documentation → completed
```

Resolved by `resolve_payment_path()` in `domain/sale_lot_paths.py`.

---

## Lead → Client conversion

Triggered automatically when:

1. Workflow advances past `qualified`, or
2. Client is linked to workflow instance.

Lead status syncs via `SaleLotLeadSyncEffect`.

---

## Reservation workflow

```text
Qualified + lot selected
    ↓
reservation (workflow state)
    ↓
Reservation entity created (status=active, lot=reserved)
    ↓
[entrada path OR cancel OR expire]
```

| Outcome | Reservation status | Lot status |
|---------|-------------------|------------|
| Convert to sale | `converted` | `in_payment` |
| Cancel | `cancelled` | `available` |
| Expire | `expired` | `available` |
| Sale cancel (post-entrada) | `cancelled` | `available` |

---

## Contract workflow

```text
entrada_recebida
    ↓
ContractService.create (installment or cash)
    ↓
contract_signed (workflow)
    ↓
Payment plan generated (installment only)
    ↓
payment_plan → in_payment
```

**Guards:**

- Contract requires paid entrada (partial path).
- Contract number unique per tenant.
- Values immutable after signing.

---

## Installment payments

```text
in_payment
    │
    ├── Caixa: POST /payments (per installment)
    │       ├── FinancialEngine allocates (penalty → interest → principal)
    │       ├── Receipt auto-issued
    │       └── Audit logged
    │
    └── When all paid → paid_off
```

Partial payments allowed; status `partial` until fully paid.

---

## Overdue installments

```text
Installment due_date passed
    ↓
FinanceCalculator.amount_owed() adds 15% penalty
    ↓
Caixa payment covers penalty + principal
    ↓
Penalty component recorded separately in payment allocation
```

Entrada due_date sync prevents false penalty when cashier confirms next day.

---

## Settlement (`paid_off`)

```text
sum(amount_paid) >= contract.total + penalties
    ↓
Contract status → paid_off
    ↓
Lot status → sold
    ↓
Workflow advance → lot_delivered
```

---

## Sale cancellation

```mermaid
flowchart TD
    S[Any non-terminal state] --> A[POST transition cancelled]
    A --> B{Approval required?}
    B -->|yes| C[Gerente approves sale.cancel]
    B -->|no| D[Execute handler]
    C --> D
    D --> E[Cancel finance tasks]
    E --> F[Reverse payments]
    F --> G[Cancel receipts]
    G --> H[Cancel contract]
    H --> I[Cancel reservations]
    I --> J[Lot → available]
    J --> K[Workflow → cancelled]
```

**Requirements:**

- Observations mandatory (min length).
- Gerente approval via Approval Engine.
- Full financial rollback (RC1 Phase 2).

**Effects:**

- `cancelled_at` timestamp set.
- Notification to deal owner.
- Dashboard KPIs exclude cancelled contracts.

---

## Approvals workflow

```text
Protected action requested
    ↓
ApprovalGateway.submit(operation_code)
    ↓
Policy match?
    ├── No  → AUTO_EXECUTED (immediate)
    └── Yes → PENDING in Gerente inbox
              ↓
         Gerente: POST /approvals/{id}/decide
              ↓
         Handler executes side effect
              ↓
         Audit + notification
```

Operations: `sale.cancel`, `payment.reverse`, `receipt.cancel`, `contract.cancel`, `reservation.cancel`, `price.change`, `discount.apply`.

---

## Future: Post-Sale

Module exists (`app/modules/post_sale/`) — service requests after `completed`.

| State | Scope |
|-------|-------|
| Post-sale services | RC1+: basic CRUD |
| DUAT workflow | Separate process (not RC1) |
| Client portal | Future phase |

---

## Lot delivery & documentation

```text
paid_off
    ↓
lot_delivered  (physical handover confirmed)
    ↓
documentation  (upload legal docs via /documentation API)
    ↓
completed      (terminal — sale closed)
```

---

## Notifications per transition

| Event | Recipients |
|-------|------------|
| Workflow advance | Actor + deal owner |
| Finance task created | Caixa queue |
| Entrada confirmed | Comercial (salesperson) |
| Sale cancelled | Deal owner |
| Approval pending | Gerente inbox |

Channel: in-app (persisted). Email/WhatsApp: log-only stubs.

---

## Terminal states

| State | Meaning |
|-------|---------|
| `completed` | Sale fully closed |
| `cancelled` | Sale aborted with rollback |

No further transitions allowed from terminal states.

---

## Validation gates

| Script | Workflow covered |
|--------|------------------|
| `scripts/fglc_lot_sale_e2e.py` | Full lot sale API path |
| `scripts/finance_task_workflow_gate.py` | Finance task handoff |
| `scripts/rc1_lot_sale_gate.sh` | Health + OpenAPI + E2E |
| `tests/test_sale_cancellation_e2e.py` | Cancel + rollback |
| `tests/test_sales_cashier_handoff.py` | Comercial/Caixa separation |

See `docs/07_TESTING.md`.
