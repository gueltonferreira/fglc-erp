# Zentra Platform

> **Canonical:** [`docs/00_PROJECT_VISION.md`](./00_PROJECT_VISION.md) + [`docs/01_ARCHITECTURE.md`](./01_ARCHITECTURE.md). This file retains extended SaaS evolution notes. Architecture

**Rule:** every design decision must answer *“Can this support hundreds of independent companies without redesign?”* If no — redesign. If yes — keep.

FGLC ERP is the **first tenant**, not the product.

---

## Layers

| Layer | Responsibility | Location |
|-------|----------------|----------|
| **Zentra Core** | Auth, RBAC, tenancy, approvals engine, company settings schema, notifications, audit, boot, validation, plugins | `app/platform/`, `app/core/`, `app/modules/approvals`, `app/modules/company`, `app/modules/notifications` |
| **Vertical** | Real-estate domain shared across tenants | `app/modules/{crm,sales,gis,finance,…}` |
| **Client pack** | Branding, locale seeds, cartography plugins | `app/clients/<id>/` |
| **Tenant** | Runtime company isolation key | `tenants` table + `tenant_id` columns |

---

## Tenant isolation

1. Table `tenants` (`slug`, `client_pack`, `config`).
2. Bootstrap tenant: slug `fglc`, deterministic UUID.
3. Core entities carry `tenant_id`: `users`, `company_settings`, `developments`, `clients`.
4. Uniqueness is **per tenant** (email, development code, client number).
5. `TenantContextMiddleware` resolves tenant from:
   - `X-Tenant-Slug` / `X-Tenant-Id`
   - `?tenant=`
   - `settings.default_tenant_slug` (default `fglc`)
6. JWT includes `tenant_id` (+ optional `tenant_slug`).
7. Auth rejects cross-tenant tokens/users.
8. Helpers: `apply_tenant_filter()`, `current_tenant_id()`, `TenantScopedMixin`.

**Next (without redesign):** add `tenant_id` to remaining domain tables (lots via development already scoped; contracts, payments, workflow, approvals, CRM) using the same mixin + Alembic pattern.

---

## Client configuration & branding

- Active pack: `CLIENT_ID` / `settings.client_id`.
- Pack registration: `app.platform.registry`.
- Branding defaults live in `app.clients.fglc.branding` and feed company seed.
- Public branding: `GET /api/v1/platform/branding?tenant=fglc`.

---

## Extension points (plugin architecture)

`app.platform.plugins.ExtensionPoint`:

- `startup_early` / `startup`
- `branding_defaults`
- `seed_config`
- `register_routes`
- `tenant_provisioned`

FGLC registers Vila Cumbula GIS on `startup_early` and branding on `branding_defaults`.

---

## Public APIs

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/v1/platform/info` | Platform + hooks inventory |
| GET | `/api/v1/platform/tenants/resolve` | Resolve tenant by slug |
| GET | `/api/v1/platform/branding` | Public login branding |

---

## Boot order

`bootstrap_platform()`:

1. Migrations + ORM verify  
2. Ensure default tenant  
3. Register approval handlers  
4. Invoke `startup_early` hooks  
5. Seed approval catalog + company settings  
6. Invoke `startup` hooks  
7. Startup validation suite (abort loud on failure)

---

## Folder structure

```text
backend/app/
  platform/           # tenancy, plugins, boot, public API, boundaries
  clients/fglc/       # branding + Vila Cumbula plugin
  core/               # config, security, schema_sync, validation
  modules/            # vertical + core feature modules
  api/v1/             # HTTP surface
```

---

## Remaining work (planned, not blockers)

1. Propagate `tenant_id` to all remaining tables.
2. Subdomain / custom-domain tenant resolution.
3. Rename `handled_by_fglc` → tenant-neutral flag.
4. Frontend tenant switcher + branding fetch from `/platform/branding`.
5. Separate packaging names from `fglc-*` when deploying multi-tenant SaaS.
