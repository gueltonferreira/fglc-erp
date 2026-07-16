# 06 — AI Rules

**Mandatory permanent development rules for all AI agents** (Cursor, Claude, GPT, Gemini, or future agents) working on this repository.

This file is the authoritative agent contract. Chat history is not.

---

## Before any code change

1. **Read `docs/04_ROADMAP.md`** — know current phase and what is PASS vs Pending.
2. **Read `docs/02_BUSINESS_RULES.md`** — know permanent rules you must not violate.
3. **Read `docs/03_WORKFLOWS.md`** — understand complete flows, not isolated endpoints.
4. **Inspect latest commits** — `git log -10 --oneline` and relevant `git diff`.
5. **Read `docs/06_AI_RULES.md`** (this file) — you are here.

---

## Architecture rules

| Rule | Detail |
|------|--------|
| **Never redesign architecture** | Layers in `docs/01_ARCHITECTURE.md` are frozen for RC1 |
| **Never modify PASS phases** | Phases 1–4 are regression-protected; changes must not break them |
| **Respect module boundaries** | Core must not import client packs (`test_zentra_architecture.py`) |
| **No speculative features** | Fix blockers and validate workflows only |
| **No duplicate code** | Extend existing services; do not reimplement parallel paths |

---

## Business rules

| Rule | Detail |
|------|--------|
| **Never bypass RBAC** | Every API uses `require_permission()` |
| **Never bypass Business Invariants** | Use `InvariantEngine` / `run_or_workflow()` |
| **Never sell a reserved lot** | Check `assert_lot_reservable` |
| **Never generate receipt without payment** | Check `assert_receipt_issue` |
| **Never create contract before confirmed entrada** | Finance Task confirm path |
| **Never let Comercial register payments** | RBAC: `payments.create` |
| **Never let Caixa advance commercial workflow** | RBAC: `workflow.sales.transition` |
| **Every financial action creates audit** | `AuditService.log()` |
| **Every workflow transition is validated** | Guards + state machine |
| **Every rollback is audited** | Cancel, reverse, receipt cancel |

---

## Development methodology

| Rule | Detail |
|------|--------|
| **Always fix root cause** | No workarounds, no silent catches |
| **Always prevent recurrence** | Add regression test for every bug fix |
| **Always create regression tests** | `backend/tests/test_*.py` |
| **Always validate complete workflows** | Run E2E gates, not isolated API calls |
| **Never validate isolated APIs** | A passing endpoint ≠ a passing workflow |
| **Minimize scope** | Smallest correct diff; no unrelated changes |
| **Match existing conventions** | Read surrounding code before writing |
| **No over-engineering** | No abstractions for one-time use |

---

## Testing requirements

Before marking work complete:

```bash
# Unit tests (affected area)
cd backend && pytest tests/test_<relevant>.py -q

# RC1 gates (when touching sales/finance/workflow)
PYTHONPATH=. python scripts/finance_task_workflow_gate.py
PYTHONPATH=. python scripts/fglc_lot_sale_e2e.py

# Full suite (before phase completion)
pytest tests/ -q
```

See `docs/07_TESTING.md` for full test inventory.

---

## Workflow validation order

When fixing or implementing sale flows, validate in this order:

```text
1. Lot Sale (Phase 1)           — must stay PASS
2. Sale Cancellation (Phase 2)  — must stay PASS
3. Installment Payments (Phase 3) — must stay PASS
4. Penalties (Phase 4)            — must stay PASS
5. Current pending phase
```

Never mark a phase PASS until its gate script and regression tests pass.

---

## Documentation rules

| Rule | Detail |
|------|--------|
| **Update docs when behaviour changes** | `docs/02`, `03`, `07` as needed |
| **Do not invent architecture** | Extract from code and tests |
| **Numbered docs are canonical** | `docs/00`–`07` supersede informal notes |
| **Do not create docs unless asked** | Exception: this knowledge base |

---

## Git rules

| Rule | Detail |
|------|--------|
| **Never commit unless asked** | User must explicitly request |
| **Never force push to main** | Warn user if requested |
| **Never skip hooks** | Unless user explicitly requests |
| **Follow commit message style** | Read `git log` before committing |

---

## Stop conditions

**Stop only when human intervention is required:**

- Production credentials or secrets needed
- Ambiguous business decision with no code default
- External service access blocked (payment gateway, email)
- Destructive production operation approval
- Phase scope conflict (feature vs blocker)

Otherwise: diagnose, fix root cause, add regression test, validate workflow, continue.

---

## Key file map

| Need | File |
|------|------|
| Vision & priorities | `docs/00_PROJECT_VISION.md` |
| Architecture | `docs/01_ARCHITECTURE.md` |
| Business rules | `docs/02_BUSINESS_RULES.md` |
| Workflows | `docs/03_WORKFLOWS.md` |
| Phase status | `docs/04_ROADMAP.md` |
| Release process | `docs/05_RELEASE.md` |
| Test inventory | `docs/07_TESTING.md` |
| Invariants | `backend/app/platform/invariants/` |
| Workflow states | `backend/app/modules/workflow/definitions/sale_lot_states.py` |
| Permissions | `backend/app/core/permissions.py` |
| Startup checks | `backend/app/core/startup_validation.py` |
| E2E gate | `backend/scripts/fglc_lot_sale_e2e.py` |

---

## Anti-patterns (never do these)

- Patch UI to hide API errors instead of fixing backend
- Add `if test_mode` bypasses for invariants or RBAC
- Skip approval engine for protected operations
- Register payment from Comercial role "temporarily"
- Mark roadmap phase PASS without running gate scripts
- Redesign folder structure or module boundaries
- Create parallel payment/receipt paths outside FinancialEngine
- Commit `.env` files or credentials

---

## Agent handoff template

When ending a session, ensure the repository state includes:

1. All fixes committed (if user requested) or clearly staged
2. Regression tests for any bug fixed
3. `docs/04_ROADMAP.md` phase status accurate
4. No failing gate scripts in touched areas
5. Root cause documented in commit message or test name

Next agent reads `docs/04_ROADMAP.md` first — not chat history.
