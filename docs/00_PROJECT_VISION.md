# 00 — Project Vision

| Field | Value |
|-------|-------|
| Product | **Zentra Platform** |
| First customer | **FGLC Grupo** (`client_id: fglc`, tenant slug `fglc`) |
| First development | **Vila Cumbula** (759 lots, Maputo) |
| Currency | Metical (Mt) |
| Current priority | **FGLC RC1** — production-ready lot sale ERP |

---

## What is Zentra Platform?

Zentra Platform is a **multi-tenant real-estate ERP** designed to support hundreds of independent companies without architectural redesign.

The backend identifies itself as platform `"zentra"` (`GET /health` → `platform: "zentra"`). The FastAPI application description is *"Zentra Platform — multi-tenant real-estate ERP"* (`backend/app/main.py`).

**Design rule** (from `docs/ZENTRA_PLATFORM.md`):

> Every design decision must answer: *"Can this support hundreds of independent companies without redesign?"* If no — redesign. If yes — keep.

---

## FGLC is the first customer, not the product

FGLC ERP is the **first tenant deployment**, not the product name.

| Concept | Implementation |
|---------|----------------|
| Platform | Zentra Core — auth, RBAC, tenancy, approvals, audit, boot |
| Vertical | Real-estate modules — CRM, sales, workflow, finance, GIS |
| Client pack | `app/clients/fglc/` — branding, Vila Cumbula catalog, GIS sync |
| Tenant | `tenants` table — slug `fglc`, deterministic UUID |

Configuration defaults (`backend/app/core/config.py`):

- `client_id = "fglc"`
- `default_tenant_slug = "fglc"`
- `app_name = "FGLC ERP"` (customer-facing label)

---

## Long-term SaaS vision

```text
Zentra Core (shared)
    ↓
Vertical modules (real-estate)
    ↓
Client packs (branding, locale, cartography plugins)
    ↓
Tenants (isolated companies)
```

Planned evolution (documented in `docs/ZENTRA_PLATFORM.md`, not RC1 blockers):

1. Propagate `tenant_id` to all remaining domain tables.
2. Subdomain / custom-domain tenant resolution.
3. Frontend tenant switcher + branding from `/api/v1/platform/branding`.
4. Separate packaging names from `fglc-*` for multi-tenant SaaS deployment.
5. Platform admin role (`platform_admin`) for Zentra operators — separate from customer roles.

---

## Current priority: FGLC RC1

RC1 delivers a **production-ready** ERP for FGLC Grupo covering:

1. Complete lot sale workflow (Lead → Completed).
2. Sales → Finance Task → Cashier → Payment handoff.
3. Sale cancellation with full financial rollback.
4. Installment payments and penalties.
5. Financial reports, backup, UAT, deployment validation.

See `docs/04_ROADMAP.md` for phase status.

---

## Architecture is frozen

For RC1:

- **No architectural redesign.**
- **No new modules** unless required to fix a production blocker.
- **No speculative improvements.**
- Changes must fix root causes, add regression protection, and pass complete workflow validation.

Layers are defined in `backend/app/platform/boundaries.py` and enforced by `backend/tests/test_zentra_architecture.py`:

| Layer | Location |
|-------|----------|
| Zentra Core | `app/platform/`, `app/core/`, approvals, company, notifications |
| Vertical | `app/modules/{crm,sales,workflow,finance,gis,…}` |
| Client pack | `app/clients/fglc/` |
| Tenant | `tenants` + `tenant_id` columns + middleware |

Core modules **must not** import client packs.

---

## Future evolution must not break RC1

Any post-RC1 change must:

1. Preserve all RC1 PASS workflows (Phases 1–4 minimum).
2. Maintain backward-compatible migrations.
3. Keep startup validation suite green (`backend/app/core/startup_validation.py`).
4. Not remove RBAC separation (e.g. Comercial cannot register payments).
5. Not bypass Business Invariants (`backend/app/platform/invariants/`).

Regression suites: see `docs/07_TESTING.md`.
