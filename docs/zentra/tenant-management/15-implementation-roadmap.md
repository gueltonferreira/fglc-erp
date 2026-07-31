# 15 — Roadmap de Implementação

> Fase 1 · Blueprint · etapas pequenas e fecháveis  
> **Não implementar nesta fase.**

Cada etapa: dependências · ficheiros prováveis · migrations · riscos · testes · DoD · rollback.

---

## FASE 2 — CONCLUÍDA (2026-07-30)

Software preparado para multi-tenancy. **FGLC em modo compatibilidade.**  
Nenhum dado migrado · nenhum backfill · `TENANT_ENFORCEMENT=off` · adapters comerciais não wired.  
Encerramento oficial: `implementation/PHASE-2-CLOSURE.md`.

| Etapa | Nome | Estado |
|-------|------|--------|
| **2.1** | Foundations | ✅ |
| **2.2** | Database Model | ✅ |
| **2.3** | Global Identity and Membership | ✅ |
| **2.4** | Tenant Enforcement and Migration Preparation | ✅ |
| **2.5** | Tenant Domain Integration | ✅ |
| **2.6** | Commercial Integration Readiness | ✅ |

**Próxima fase:** FASE 3 — FGLC Migration and Activation  
**3.1:** ✅ activação controlada do tenant FGLC — `implementation/07-fglc-tenant-activation-implementation.md`  
**3.2:** ✅ Commercial Backfill Dry Run — `implementation/08-commercial-backfill-dry-run-implementation.md`  
**3.2A:** ✅ Orphan Resolution / classificação — `implementation/08a-orphan-resolution-implementation.md`  
**3.3:** ✅ Commercial Backfill Apply Preparation — `implementation/09-commercial-backfill-apply-preparation.md`  
**3.4:** ✅ Controlled Apply (fluxo + rehearsal; live bloqueado) — `implementation/10-controlled-apply-implementation.md`  
**3.5:** ✅ GO/NO-GO preflight (zero writes) — `implementation/11-go-nogo-preflight.md`  
**3.6:** ✅ Eliminação bloqueadores GO/NO-GO — `implementation/12-blocker-elimination.md`  
**3.7:** ✅ Dress rehearsal (clone) — `implementation/13-dress-rehearsal.md`  
**Seguinte (não iniciada):** Execução real do backfill em produção (após certs)

---

### 1. Foundations ✅
- **Dep:** nenhuma
- **Ficheiros:** feature flags config; docs operacionais
- **Mig:** não
- **Risco:** baixo
- **DoD:** flags `TENANT_ENFORCEMENT`, `ALLOW_DEFAULT_TENANT` documentadas
- **Rollback:** flags off
- **Estado:** concluída 2026-07-29 — ver `implementation/01-foundations-implementation.md`
- **Fase 2:** 2.1

### 2. Database model (platform tables) ✅
- **Dep:** 1
- **Ficheiros:** `models/tenant.py` extend; novos models subscription/membership/…
- **Mig:** sim (add status, plans, jobs…)
- **Risco:** médio — não quebrar seed FGLC
- **Testes:** models/constraints
- **DoD:** tabelas criadas; documentação `implementation/02-*` criada; seeds referenciais idempotentes; FGLC row intacta
- **Rollback:** downgrade alembic
- **Estado:** concluída 2026-07-29 — ver `implementation/02-database-model-implementation.md`
- **Fase 2:** 2.2

### 3. Tenant context / resolver ✅
- **Dep:** 2 parcial
- **Ficheiros:** `platform/tenancy/*`, middleware, deps
- **Mig:** `tenant_domains` opcional (ainda deferred)
- **Risco:** alto se remover fallback cedo demais
- **Testes:** resolution precedence
- **DoD:** foundations + resolver; prod sem fallback silencioso (flag)
- **Rollback:** reactivar fallback
- **Estado:** concluída nas Foundations (2.1) — ver `implementation/01-foundations-implementation.md`

### 3b. Tenant enforcement + migration prep ✅
- **Dep:** 1–4
- **Ficheiros:** `enforcement.py`, `migration_prep/*`, `tenant_entity_associations`
- **Mig:** 042
- **Risco:** médio se activar `hard` cedo demais
- **Testes:** 32 novos; soft vs hard; dry-run; associations
- **DoD:** modes `off|soft|hard`; inventory dry-run; **sem backfill**
- **Rollback:** `TENANT_ENFORCEMENT=off`
- **Estado:** concluída 2026-07-30 — ver `implementation/04-tenant-enforcement-implementation.md`
- **Fase 2:** 2.4

### 3c. Tenant domain integration ✅
- **Dep:** 3b
- **Ficheiros:** `platform/domain/*`, `modules/domain_tenancy/*`
- **Mig:** **não** (sem alteração de tabelas comerciais)
- **Risco:** baixo — opt-in; routers FGLC intactos
- **Testes:** 25 novos (registry, joins, guard, compat)
- **DoD:** abstrações + serviços preparados; scoping via join; **sem backfill**
- **Rollback:** remover módulo domain (sem impacto ERP)
- **Estado:** concluída 2026-07-30 — ver `implementation/05-tenant-domain-integration.md`
- **Fase 2:** 2.5

### 3d. Commercial integration readiness ✅
- **Dep:** 3c (+ 2.3–2.4)
- **Ficheiros:** `modules/commercial_tenancy/*`, flag readiness
- **Mig:** **não**
- **Risco:** baixo — adapters only; wiring permanently off
- **Testes:** readiness + regressão domain/enforcement/identity/foundations
- **DoD:** adapters por módulo comercial; API status flag-gated; **sem backfill**; routers FGLC intactos
- **Rollback:** `COMMERCIAL_TENANCY_READINESS_ENABLED=false` / remover módulo
- **Estado:** concluída e selada 2026-07-30 — ver `implementation/06-commercial-integration-readiness.md`
- **Fase 2:** 2.6 · **encerra a Fase 2**

### 4. Global identity + membership ✅
- **Dep:** 2
- **Ficheiros:** `modules/identity/*`, flags, `legacy_identity_links`
- **Mig:** 041 (`legacy_identity_links`)
- **Risco:** alto (login)
- **Testes:** dual-read; invitations; switch-tenant (flag off)
- **DoD:** serviços + APIs; 37 testes; login FGLC intacto; **sem backfill**
- **Rollback:** flags off (`GLOBAL_IDENTITY_DUAL_READ=false`)
- **Estado:** concluída 2026-07-29 — ver `implementation/03-global-identity-membership-implementation.md`
- **Fase 2:** 2.3

### 5. RBAC evolution
- **Dep:** 4
- **Ficheiros:** permissions.py, rbac_sync, roles tenant-scoped
- **Mig:** roles.tenant_id nullable
- **Risco:** médio
- **Testes:** platform.* denied to tenant
- **DoD:** family platform roles
- **Rollback:** sync old ROLE_PERMISSIONS

### 6. Tenant lifecycle API
- **Dep:** 2–3
- **Ficheiros:** platform API router expand
- **Mig:** status_history
- **Risco:** médio
- **Testes:** state machine transitions
- **DoD:** activate/suspend/reactivate/terminate
- **Rollback:** disable endpoints

### 7. Provisioning
- **Dep:** 6, job runner mínimo
- **Ficheiros:** provisioning service, job table worker
- **Mig:** provisioning_jobs
- **Risco:** alto
- **Testes:** idempotency, resume
- **DoD:** create tenant 202→TRIAL
- **Rollback:** mark jobs dead; manual cleanup guide

### 8. Plans / features / limits
- **Dep:** 2, 6
- **Ficheiros:** entitlement service; deps require_feature
- **Mig:** plans/features/limits/usage
- **Risco:** médio
- **Testes:** merge entitlement; enforce limit
- **DoD:** Starter/Pro/Enterprise seed; API features/limits
- **Rollback:** allow-all flag

### 9. Branding / domains
- **Dep:** 3, company_settings
- **Ficheiros:** domains service; frontend branding
- **Mig:** tenant_domains
- **Risco:** DNS/SSL ops
- **Testes:** verify token flow (mock)
- **DoD:** subdomain default + branding GET
- **Rollback:** serve company_settings only

### 10. Platform admin backend
- **Dep:** 6–9
- **Ficheiros:** `/platform/tenants*` completo
- **DoD:** critérios API doc 08
- **Rollback:** feature flag routes

### 11. Platform admin frontend
- **Dep:** 10
- **Ficheiros:** `frontend/src/pages/platform/*`
- **DoD:** lista/criar/detalhe/jobs
- **Rollback:** hide nav

### 12. Tenant admin UI
- **Dep:** 8–9, company UI existente
- **Ficheiros:** settings tenant panels
- **DoD:** branding/users/usage
- **Rollback:** hide routes

### 13. FGLC migration (execução) — **FASE 3**
- **3.1 Tenant activation (platform rows):** ✅ — dry_run default; sem backfill comercial
- **3.2 Commercial backfill dry-run:** ✅ — inventário + projecção + checksums; **sem persistência**; apply bloqueado; decisão **NO-GO** até remediação de órfãos
- **3.2A Orphan resolution:** ✅ — 975 classificados; 919 AUTO + 56 EXCLUDE; 0 blockers; decisão **GO** para preparação
- **3.3 Apply preparation:** ✅ — 10 engines READINESS ONLY; checkpoints/rollback/resume/batches preparados; **sem escrita**
- **3.4 Controlled apply:** ✅ — fluxo prepare/confirm/start/pause/resume/rollback/status/verify; rehearsal sem UPDATE; live bloqueado
- **3.5 GO/NO-GO preflight:** ✅ — validação final; relatório GO/NO-GO; **zero writes**; live ainda bloqueado
- **3.6 Blocker elimination:** ✅ — schema 043 nullable; operational gates; GO técnico; 0 blockers
- **Execução real do backfill:** **não iniciada** (requer backup+janela certificados + unlock live)
- **Dep:** Fase 2 completa (2.1–2.6); 3.1 selada (`0c43a9f`) antes de 3.2
- **Ficheiros 3.2–3.5:** `modules/commercial_backfill/*`; docs `implementation/08-*` / `08a-*` / `09-*` / `10-*` / `11-*`
- **Risco:** **crítico** na execução live (pós-GO)
- **DoD 3.5:** preflight completo; blockers/riscos explícitos; apply **não** executado; `tenant_id` vazio; enforcement OFF
- **Rollback 3.5:** N/A (nada escrito)
- **Nota:** Sem iniciar execução automaticamente. `POST /execute-apply` → 403. `GET /go-nogo/allow-apply` → allowed=false.

### 14. Security hardening
- **Dep:** 13
- **Ficheiros:** RLS, rate limit, storage prefix
- **DoD:** T1–T8 + RLS smoke
- **Rollback:** RLS off

### 15. Tests (battery)
- **Dep:** 14
- **DoD:** doc 13 completo em CI

### 16. Documentation
- **Dep:** implementação real
- **Ficheiros:** actualizar este directório + ZENTRA_PLATFORM.md
- **DoD:** zero drift conhecido

### 17. Staging validation
- **Dep:** 15–16
- **DoD:** 2 tenants + UAT sign-off

### 18. Production rollout
- **Dep:** 17
- **DoD:** flags hard; monitor 72h; GO criteria doc 14

---

## Sequência crítica (caminho feliz)

```text
1 → 2 → 3 → 4 → 5
        ↘ 6 → 7 → 8 → 9 → 10 → 11 → 12
                              ↘ 13 → 14 → 15 → 16 → 17 → 18
```
