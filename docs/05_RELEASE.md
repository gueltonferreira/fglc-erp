# 05 — Release

RC1 release process, checklists, and deployment.

**Sources:** `backend/scripts/entrypoint.sh`, `docker-compose.prod.yml`, `backend/app/core/startup_validation.py`, gate scripts.

---

## RC1 checklist

### Pre-release

- [ ] All RC1 phases 1–5 marked **PASS** in `docs/04_ROADMAP.md`
- [ ] `pytest backend/tests/` green
- [ ] `scripts/rc1_lot_sale_gate.sh` PASS
- [ ] `scripts/finance_task_workflow_gate.py` 10/10 PASS
- [ ] `scripts/fglc_lot_sale_e2e.py` 36/36 PASS
- [ ] `test_sale_cancellation_e2e.py` PASS
- [ ] No `SECRET_KEY=change-me` in production `.env`
- [ ] `SEED_DEMO=false` in production
- [ ] Documentation updated (`docs/00`–`07`, `CHANGELOG.md`)

### Release artifacts

- [ ] Git tag (e.g. `v1.0.0-rc1`)
- [ ] Migration head verified: `033_finance_tasks`
- [ ] Docker images built and pushed
- [ ] `.env` production values documented (no secrets in repo)

---

## Migration checklist

Migrations: `backend/alembic/versions/` (001–033).

### Apply

```bash
cd backend
alembic upgrade head
```

Entrypoint runs migrations automatically on boot (`scripts/entrypoint.sh`).

### Verify

```bash
alembic current
# Expected: 033_finance_tasks (head)
```

### Key migrations (RC1)

| Migration | Feature |
|-----------|---------|
| 024 | User access management |
| 025–026 | Approval engine |
| 027 | Company configuration |
| 029 | Zentra tenancy |
| 030 | Development Zentra gate |
| 031 | Drop legacy global uniques |
| 032 | Notifications |
| 033 | Finance tasks |

### Rollback

- Alembic downgrade one step at a time only on staging.
- Production rollback: restore from backup (Phase 6) — do not downgrade in production without DBA review.

---

## Startup validation

Runs on every boot via `bootstrap_platform()` → `run_startup_validation_suite()`.

**9 checks** (`backend/app/core/startup_validation.py`):

| # | Check | Module |
|---|-------|--------|
| 1 | `configuration` | `app.core.config` |
| 2 | `environment_variables` | `DATABASE_URL`, `SECRET_KEY` |
| 3 | `database_connectivity` | PostgreSQL asyncpg |
| 4 | `tenant_unique_constraints` | Per-tenant uniques |
| 5 | `lot_workflow_consistency` | Lot status vs workflows |
| 6 | `dependency_graph` | Critical imports |
| 7 | `router_registration` | Required HTTP routes |
| 8 | `lifespan_wiring` | FastAPI lifespan |
| 9 | `startup_events` | Approval handlers + logging |

**Failure behaviour:** Application aborts startup with full diagnostic to stderr.

**Test:** `backend/tests/test_startup_validation.py`

### Required routes (sample)

```text
GET  /health
GET  /api/v1/platform/info
POST /api/v1/auth/login
GET  /api/v1/finance-tasks
POST /api/v1/workflow/sales/{instance_id}/entrada-handoff
POST /api/v1/workflow/sales/{instance_id}/transition
```

### Required approval handlers

```text
payment.reverse, receipt.cancel, contract.cancel,
reservation.cancel, sale.cancel, discount.apply,
price.change, payment.register
```

---

## Smoke tests

### Quick health

```bash
curl -sf http://localhost:8000/health | jq .
# platform: "zentra", status: ok
```

### RC1 lot sale gate

```bash
cd backend
./scripts/rc1_lot_sale_gate.sh
# [rc1-lot-sale-gate] PASS
```

### Finance task gate

```bash
cd backend
PYTHONPATH=. python scripts/finance_task_workflow_gate.py
# 10/10 PASS
```

### Installment payments gate (Phase 5)

```bash
cd backend
PYTHONPATH=. python scripts/installment_payments_gate.py
# 12/12 PASS
```

### Full business validation

```bash
cd backend
PYTHONPATH=. python scripts/fglc_business_validation.py
# Writes /tmp/fglc_business_validation.json
```

### Unit test suite

```bash
cd backend
pytest tests/ -q
```

---

## Rollback plan

### Application rollback

1. Deploy previous Docker image tag.
2. If schema incompatible, restore database from backup (do not downgrade migrations in prod).
3. Verify `/health` and startup validation PASS.
4. Run `rc1_lot_sale_gate.sh` on restored environment.

### Data rollback (sale cancel)

Application-level rollback is built in (Phase 2):

- Reverse payments → refund status
- Cancel receipts
- Cancel contract
- Cancel reservations
- Lot → available
- Full audit trail

### Finance reversal

Requires Gerente approval (`payment.reverse` operation).

---

## Deployment process

### Development

```bash
docker compose up -d
# API: :8000, FE: :5173, DB: :5432
```

### Production

```bash
docker compose -f docker-compose.prod.yml up -d --build
# Nginx: port 80
```

### Entrypoint sequence

```text
1. alembic upgrade head
2. seed_rbac.py (idempotent)
3. sync_vila_cumbula_gis.py (FGLC client pack)
4. seed_demo.py (only if SEED_DEMO=true)
5. uvicorn (4 workers in prod)
```

### Environment variables

| Variable | Required | Notes |
|----------|----------|-------|
| `DATABASE_URL` | Yes | `postgresql+asyncpg://…` |
| `SECRET_KEY` | Yes | Must not be default in prod |
| `CORS_ORIGINS` | Yes | Frontend origin(s) |
| `APP_ENV` | Yes | `production` in prod |
| `SEED_DEMO` | No | `false` in prod |
| `CLIENT_ID` | No | Default `fglc` |
| `DEFAULT_TENANT_SLUG` | No | Default `fglc` |

---

## Production checklist

### Security

- [ ] `SECRET_KEY` is cryptographically random
- [ ] `APP_ENV=production`
- [ ] `DEBUG=false`
- [ ] CORS limited to production domain
- [ ] Database credentials not in git
- [ ] Uploads directory backed up

### Operations

- [ ] PostgreSQL healthcheck passing
- [ ] Startup validation PASS in logs
- [ ] `lot_workflow_consistency` PASS
- [ ] Log aggregation configured
- [ ] Disk space monitoring for uploads/

### Functional

- [ ] Login works for all 4 demo roles (then change passwords)
- [ ] Finance task queue visible to Caixa
- [ ] Gerente approval inbox works
- [ ] GIS map loads Vila Cumbula lots
- [ ] Dashboard stats reflect live data

### Demo credentials (change before GO LIVE)

| Role | Email | Password |
|------|-------|----------|
| Admin | `admin@fglc.com` | `Admin@123` |
| Comercial | `comercial@fglc.com` | `Comercial@123` |
| Caixa | `caixa@fglc.com` | `Caixa@123` |
| Gerente | `gerente@fglc.com` | `Gerente@123` |

Header: `X-Tenant-Slug: fglc`

---

## Known issues

| Issue | Impact | Workaround |
|-------|--------|------------|
| Email/WhatsApp notifications are stubs | No external delivery | In-app notifications work |
| Price change history incomplete | RN-LOT-03 partial | Admin approval for price.change |
| DUAT not a separate workflow | Manual documentation step | Use documentation module |
| `fglc_business_validation.py` defaults to port 8001 | Script config | Set `BASE` env or edit script |

---

## Release gate summary

```text
Phase 1–5 PASS
    ↓
pytest green
    ↓
rc1_lot_sale_gate.sh PASS
    ↓
installment_payments_gate.py PASS
    ↓
startup_validation PASS (on boot)
    ↓
Phase 6–10 complete
    ↓
GO LIVE
```
