# 10 — Migração da FGLC para Tenant Oficial

> Fase 1 · Blueprint · **não executar nesta fase**  
> Objectivo: FGLC = primeiro tenant oficial **sem perda de dados**, produção contínua.

---

## 1. Estado de partida (já no código)

- Tenant bootstrap `fglc` com UUID `a0000000-0000-4000-8000-0000000000f1`
- `tenant_id` já preenchido em: users, company_settings, developments, clients, finance_tasks, notifications, development_obligations, settlement_obligations
- Client pack `fglc` + Vila Cumbula
- PLATFORM_ADMIN e gate de developments

Isto **não** completa o isolamento: falta `tenant_id` no resto do domínio + identidade global + remoção do fallback silencioso.

---

## 2. Inventário de dados (checklist)

| Área | Tabelas / artefactos | Critério de validação |
|------|----------------------|------------------------|
| Identidade | users, roles, permissions | counts; emails únicos |
| Empresa | company_settings | branding/legal_name |
| Empreendimentos/lotes | developments, lots, maps | counts; soma áreas |
| CRM | leads, contacts, follow-ups, agenda, reminders | counts por estado |
| Clientes | clients | count; sample NUIT |
| Reservas | reservations | activas vs histórico |
| Negócios | workflow_instances, transitions, events | por estado |
| Contratos | contracts, documents/PDF | count; total_amount sum |
| Financeiro | payments, receipts, receivables, allocations, cash_sessions, finance_tasks | totais pagos; recibos |
| Pós-venda / settlements / obligations | * | counts |
| Approvals | approval_* | requests abertos |
| Audit | audit_logs | count; min/max created_at |
| Uploads | `uploads/**` | file count / bytes |
| Config GIS | vila_cumbula data | geometries |

Gerar relatório `TenantMigrationStatus.checksums` **antes** e **depois** de cada fase.

---

## 3. Fases de migração (zero downtime preferível)

### Fase M0 — Preparação
- Congelar schema incompatível; feature flags `tenant_enforcement=soft`
- Dual-write prep: novos inserts já com `tenant_id` onde coluna exista
- Backup full + restore drill

### Fase M1 — Backfill `tenant_id` domínio
- Alembic: add nullable → backfill `FGLC_TENANT_ID` via joins (lot→development, contract→…, workflow→…) → NOT NULL + índices/uniques
- Ordem sugerida: lots → reservations/contracts → payments/receipts/documents → workflows → CRM → finance → approvals → audit
- Validar: `COUNT(*) FILTER (WHERE tenant_id IS NULL) = 0`

### Fase M2 — Identidade global
- Criar `global_users` + `tenant_memberships` a partir de `users` FGLC
- Mapear `platform.admin@zentra.io` para platform principal
- Flag `AUTH_DUAL_READ=1`: login aceita legacy user id **ou** global
- Sem obrigar reset de passwords (rehash/copy hash)

### Fase M3 — Enforcement
- `tenant_enforcement=hard` em staging
- Remover fallback FGLC em staging
- Testes anti-fuga com tenant shadow `zentra_demo`

### Fase M4 — Cutover produção
- Manutenção curta opcional (minutos) se uniques/rebuild
- Ligar hard enforcement
- Monitor 24–72h
- Desligar dual-read após estabilidade

### Fase M5 — Higiene
- Deprecar defaults ORM `FGLC_TENANT_ID` em código novo
- Documentar FGLC apenas como tenant + client pack

---

## 4. Associação (mapeamento)

| Origem | Destino |
|--------|---------|
| Tenant row existente | canónico (não recriar) |
| users | global_users + membership tenant FGLC |
| company_settings | inalterado (já tenant-scoped) |
| developments/clients | já tenant-scoped |
| lots…audit | backfill |
| uploads | mover para `uploads/{tenant_id}/…` (lazy rewrite ou job) |
| branding | company_settings + platform branding API |

---

## 5. Validação de totais

Scripts de gate (padrão dos `*_gate.py` existentes):

- Soma `contracts.total_amount`, `payments.amount_paid`, contagem receipts
- Contagem workflows por `current_state`
- Diff zero vs snapshot pré-migração

---

## 6. Rollback

| Momento | Acção |
|---------|--------|
| Durante backfill | restaurar backup; coluna nova drop |
| Após dual-read | `AUTH_DUAL_READ` + `enforcement=soft` |
| Pós-cutover hard | feature flag off + hotfix filters; restore só se corrupção |

**Não** apagar tenant FGLC em rollback.

---

## 7. Compatibilidade e feature flags

| Flag | Função |
|------|--------|
| `TENANT_ENFORCEMENT=off\|soft\|hard` | soft=log mismatch; hard=403; default `off` (Phase 2.4) |
| `ALLOW_DEFAULT_TENANT` | só dev |
| `AUTH_DUAL_READ` | legacy users (alias conceptual de `GLOBAL_IDENTITY_DUAL_READ`) |
| `UPLOADS_TENANT_PREFIX` | paths novos |
| `GLOBAL_IDENTITY_ENABLED` | master switch identidade global (Fase 2.3) |
| `GLOBAL_IDENTITY_DUAL_READ` | resolve `GlobalUser` via `legacy_identity_links` após login legacy |
| `GLOBAL_IDENTITY_DUAL_WRITE` | **off** — não cria links/users automaticamente |
| `GLOBAL_IDENTITY_LOGIN_ENABLED` | **off** — login directo por `global_users` |
| `LEGACY_USER_FALLBACK_ENABLED` | continua login FGLC se link inexistente |
| `REQUIRE_ACTIVE_MEMBERSHIP` | **off** — membership não bloqueia login legacy ainda |
| `ALLOW_TENANT_SWITCHING` | **off** — `/auth/switch-tenant` desactivado |
| `MIGRATION_PREP_ENABLED` | dry-run inventory/associations (Phase 2.4); **nunca** implica backfill |

### 7.1 Fase 2.3 — preparação (sem migração em massa)

**Estado:** concluída 2026-07-29 — ver `implementation/03-dual-identity-runbook.md`.

- Tabela `legacy_identity_links` (migration 041) criada; **sem backfill**.
- Utilizadores FGLC **não** migrados automaticamente para `global_users`.
- Passwords FGLC **inalteradas**.
- Login FGLC intacto; dual-read só activo quando link explícito existir.
- Critérios para activar `GLOBAL_IDENTITY_LOGIN_ENABLED` e `REQUIRE_ACTIVE_MEMBERSHIP` documentados no runbook.

### 7.2 Fase 2.4 — enforcement + migration prep

**Estado:** concluída 2026-07-30 — ver `implementation/04-tenant-enforcement-implementation.md`.

- Modes `TENANT_ENFORCEMENT=off|soft|hard` (default `off`).
- Soft: conflitos logados, não bloqueiam; hard: 403/401.
- Inventário estático + dry-run checksum; tabela `tenant_entity_associations` para associações **planeadas**.
- **Sem** backfill comercial; **sem** migração em massa de utilizadores.

### 7.3 Fase 3.1 — activação controlada do tenant FGLC

**Estado:** implementada 2026-07-30 — ver `implementation/07-fglc-tenant-activation-*.md`.

- Tenant / domínio / branding / settings / plano interno / roles / identity bootstrap **opt-in**.
- Default `FGLC_TENANT_ACTIVATION_MODE=dry_run`; apply bloqueado em produção.
- **Sem** backfill comercial; **sem** alteração de passwords; login legado intacto.
- Critérios para 3.2: dry-run limpo + apply staging + login FGLC validado.

### 7.4 Fase 3.2 — commercial backfill dry-run

**Estado:** implementada 2026-07-30 — ver `implementation/08-commercial-backfill-*.md`.

- Inventário A–H + regras de derivação + ordem futura + checksums.
- Default `COMMERCIAL_BACKFILL_MODE=dry_run`; `COMMERCIAL_BACKFILL_ALLOW_APPLY` hard-blocked.
- **Sem** preenchimento de `tenant_id`; **sem** apply; **sem** migration de schema em produção.
- Decisão dry-run local: **NO-GO** (órfãos em leads/workflows/CRM/audit) — ver `08-commercial-backfill-go-no-go.md`.
- Critérios para 3.3: órfãos remediados + dry-run limpo em staging + schema nullable preparado.

### 7.5 Fase 3.2A — classificação de órfãos

**Estado:** implementada 2026-07-31 — ver `implementation/08a-orphan-*.md`.

- 975 órfãos classificados (A–L); 919 AUTO_RESOLVABLE; 56 SAFE_EXCLUSION; 0 blockers.
- Regras alternativas documentadas; mapping/repair preparados (0 rows nesta base).
- **Sem** resolução aplicada; **sem** tenant_id escrito; apply continua bloqueado.
- Decisão: **GO** para Fase 3.3 (Apply Preparation).

### 7.6 Fase 3.3 — apply preparation (readiness only)

**Estado:** implementada 2026-07-31 — ver `implementation/09-commercial-backfill-*.md`.

- 10 componentes de apply preparados; batch/checkpoint/rollback/resume/auditoria in-memory.
- **Sem** UPDATE/INSERT/DELETE; **sem** `tenant_id` preenchido; `POST /execute-apply` → 403.
- Critérios para 3.4: dual confirmation + fluxo controlado + rehearsal de batches.

### 7.7 Fase 3.4 — controlled apply (implementation)

**Estado:** implementada 2026-07-31 — ver `implementation/10-controlled-apply-*.md`.

- Fluxo completo: prepare / confirm / start / pause / resume / rollback / status / verify (CLI + API).
- Dual confirmation obrigatória; execução por batches com checkpoints, validação pré/pós, métricas e auditoria.
- **Start = rehearsal** (sem UPDATE); `controlled_apply_live_enabled()` e `allow_apply` hard-blocked.
- **Sem** Apply live; **sem** `tenant_id` preenchido; produção intacta; `TENANT_ENFORCEMENT=off`.
- Critérios para 3.5: staging window + schema nullable + backup certificado + GO operacional.

### 7.8 Fase 3.5 — GO/NO-GO preflight

**Estado:** implementada 2026-07-31 — ver `implementation/11-go-nogo-*.md`.

- Preflight completo (engines, integridade, orphans, schema, backup, janela, rollback/resume/batches/tempo/impacto).
- Relatório GO/NO-GO com blockers, riscos, dependências e estratégias.
- Decisão local actual: **NO-GO** (schema `tenant_id` ausente + backup/janela não certificados).
- **Sem** escrita; **sem** Apply; **sem** `tenant_id`; enforcement OFF.
- Próximo: eliminação de blockers (3.6) / execução real após certs.

### 7.9 Fase 3.6 — eliminação de bloqueadores GO/NO-GO

**Estado:** implementada 2026-07-31 — ver `implementation/12-blocker-elimination.md`.

- Schema: alembic 043 (`tenant_id` nullable, sem fill).
- Backup/janela: gates operacionais de execução (não blockers técnicos).
- Decisão GO/NO-GO: **GO** (0 blockers); Apply live continua bloqueado.
- **Sem** fill de `tenant_id`; enforcement OFF.

### 7.10 Fase 3.7 — dress rehearsal

**Estado:** concluída 2026-07-31 — ver `implementation/13-dress-rehearsal.md`.

- Simulação completa em `fglc_erp_dress_rehearsal` (clone).
- Apply + rollback + resume + validações: **SUCESSO**.
- Produção / `fglc_erp` oficial: **não alterada**.

---



## 8. Testes obrigatórios pré-cutover

- Suite actual FGLC (vendas, caixa, settlements) verde
- Novo: 2º tenant não vê dados FGLC
- Token FGLC rejeitado em contexto demo
- Jobs (quando existirem) com tenant explícito
- Backup restore FGLC sample

---

## 9. Momento de cutover recomendado

Após: A1 completo (tenant_id domínio) + staging hard enforcement + UAT FGLC + backup certificado.  
**Não** acoplar cutover ao lançamento do 2º cliente comercial no mesmo dia.
