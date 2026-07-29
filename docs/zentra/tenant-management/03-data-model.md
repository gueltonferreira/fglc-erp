# 03 — Modelo de Dados (Tenant Management)

> Fase 1 · Blueprint · ERD lógico  
> Compatível com: `tenants` (029), `users.tenant_id`, `company_settings`, `TenantScopedMixin`  
> **Atualizado/implementado na Fase 2.2 (Database model - plataforma).**
>
> Detalhe físico (tabelas, constraints, triggers, seeds e migrations) em:
> - `implementation/02-database-model-implementation.md`
> - `implementation/02-reference-seed-catalog.md`

---

## 1. Princípios

1. **Tenant** é a unidade de isolamento comercial (empresa cliente Zentra).
2. **Global identity** separa “quem é a pessoa” de “a que empresa pertence”.
3. Catálogos de **plano/feature** são globais; **entitlements** são por tenant.
4. Tabelas de domínio existentes ganham `tenant_id` (estratégia A); novas entidades de plataforma vivem sob prefixo claro (`tenants`, `subscriptions`, …).
5. Soft delete por omissão em entidades de negócio; hard delete só em dados efémeros ou após período de retenção pós-`TERMINATED`.
6. IDs internos: UUID v4 (como hoje). IDs públicos opcionais: `slug` / `public_code` não adivinháveis para URLs.

---

## 2. Identidade — fonte de verdade

| Conceito | Fonte de verdade | Notas |
|----------|------------------|-------|
| Pessoa humana / conta global | `global_users` | Email global único (normalizado) |
| Pertenca a empresa | `tenant_memberships` | N:N; um membership activo por (user, tenant) |
| Credenciais | `global_users.hashed_password` (+ futuras MFA) | Login resolve memberships |
| Papel operacional | `user_roles` / membership.role | Escopo = tenant (exceto platform roles) |
| Utilizador legado FGLC | `users` actual | Mantido no período de compatibilidade; ver §8 |

**Multi-empresa:** sim — um `global_user` pode ter vários `tenant_memberships`.  
**Super Admin Zentra:** memberships/roles **platform-scoped** (sem dados de cliente) ou flag `is_platform_principal` + roles em `platform_roles` — **não** reutilizar `users.is_superuser` de tenant como autoridade de plataforma a longo prazo.

---

## 3. Entidades (ERD lógico)

### 3.1 Tenant

| Campo | Tipo | Obrig. | Notas |
|-------|------|--------|-------|
| id | UUID PK | sim | |
| slug | varchar(64) UK | sim | lowercase, imutável após ACTIVE |
| name | varchar(200) | sim | |
| status | varchar(32) | sim | máquina de estados (doc 06) |
| client_pack | varchar(64) | sim | default `generic`; FGLC=`fglc` |
| is_active | bool | sim | derivado/cache de status∈{TRIAL,ACTIVE,…} |
| config | jsonb | não | flags operacionais |
| public_id | varchar(32) UK | sim | id externo curto |
| created_at / updated_at / deleted_at | timestamptz | | soft delete |

**Índices:** `(slug)`, `(status)`, `(is_active, deleted_at)`, `(client_pack)`  
**Relação actual:** estende `tenants` existente (adicionar `status`, `public_id`; manter seed FGLC).

### 3.2 TenantDomain

| Campo | Tipo | Obrig. |
|-------|------|--------|
| id | UUID PK | |
| tenant_id | UUID FK | sim |
| host | varchar(255) UK | sim | `acme.zentra.app` ou `erp.acme.co.mz` |
| kind | varchar(20) | sim | `subdomain` \| `custom` |
| is_primary | bool | sim | |
| verified_at | timestamptz | não | |
| ssl_status | varchar(20) | sim | `pending`\|`active`\|`error` |
| dns_txt_token | varchar(128) | não | verificação |
| deleted_at | | soft |

**Unique:** `host`. **Index:** `(tenant_id, is_primary)`.

### 3.3 TenantBranding

Campos alinhados com `company_settings` existentes (logo, cores, trade_name…):

Opção recomendada: **não duplicar** branding completo — `TenantBranding` é vista lógica sobre `company_settings` **ou** tabela fina com overrides.  
Blueprint: tabela `tenant_branding` 1:1 com tenant **ou** promover `company_settings` como branding+settings (já existe). **Decisão pendente:** consolidar vs separar (ver README).

Campos mínimos se tabela própria: `logo_url`, `favicon_url`, `primary_color`, `secondary_color`, `accent_color`, `product_display_name`, `support_email`, `footer_html`, `email_template_overrides` jsonb.

**Atualização Fase 2.2:** a implementação física decidiu criar tabelas dedicadas (`tenant_branding` e `tenant_settings`) com cardinalidade 1:1 por `tenant_id` para permitir overrides por tenant sem acoplamento a `company_settings`.

### 3.4 TenantSettings

**Atualização Fase 2.2:** implementamos a tabela física `tenant_settings` (com versionamento via `business_rules_version`) para suportar configurações por tenant sem depender exclusivamente de `company_settings`.

Preferir evoluir `company_settings` (já 1:1 por tenant) em vez de nova tabela genérica.  
Novos namespaces JSONB: `modules_enabled`, `locale`, `timezone`, `data_retention`.

### 3.5 TenantStatusHistory

| Campo | Tipo |
|-------|------|
| id | UUID PK |
| tenant_id | FK |
| from_status | varchar |
| to_status | varchar |
| reason | text |
| actor_global_user_id | UUID nullable |
| actor_role | varchar |
| metadata | jsonb |
| created_at | timestamptz | **append-only, sem soft delete** |

### 3.6 SubscriptionPlan

Catálogo global: `code` UK (`starter`, `professional`, `enterprise`), `name`, `description`, `is_public`, `sort_order`, preços referenciais jsonb, soft delete.

### 3.7 PlanFeature / PlanLimit

- `plan_features(plan_id, feature_code, enabled)`
- `plan_limits(plan_id, limit_code, limit_value numeric, period)`  
Códigos estáveis: `users.max`, `storage.mb`, `modules.crm`, `api.requests_per_day`, …

### 3.8 Subscription

| Campo | Notas |
|-------|--------|
| tenant_id | 1 activa no máximo (partial unique where status active/trial) |
| plan_id | FK |
| status | `trial`\|`active`\|`past_due`\|`cancelled` |
| trial_ends_at / current_period_start/end | |
| cancel_at_period_end | bool |

### 3.9 TenantFeature

Overrides: feature_code, enabled, source (`plan`\|`addon`\|`custom`\|`restriction`), expires_at.

**Atualização Fase 2.2:** a implementação física usa:
- `tenant_feature_overrides` (chave: `tenant_id`, `feature_key`, `source`)
- `tenant_limit_overrides` (chave: `tenant_id`, `limit_key`, `source`)

### 3.10 TenantUsage

Snapshots ou counters: `metric_code`, `period_start`, `period_end`, `value`, `updated_at`.  
Unique `(tenant_id, metric_code, period_start)`.

### 3.11 GlobalUser

| Campo | Notas |
|-------|--------|
| id | UUID PK |
| email | UK global (citext) |
| full_name | |
| hashed_password | |
| is_active | |
| must_change_password | |
| failed_login_attempts / locked_until | |
| mfa_enabled / mfa_secret_enc | futuro |
| created_at / updated_at / deleted_at | |

### 3.12 TenantMembership (aka TenantUser)

| Campo | Notas |
|-------|--------|
| id | UUID PK |
| tenant_id | FK |
| global_user_id | FK |
| status | `invited`\|`active`\|`disabled` |
| is_owner | bool |
| default_role_code | ou FK role |
| joined_at / disabled_at | |
| Unique | `(tenant_id, global_user_id)` |

### 3.13 Role / Permission / RolePermission / UserRole

**Evolução:**

- Manter catálogo global de `permissions`.
- `roles`: adicionar `tenant_id NULL` = role de sistema; `tenant_id` preenchido = role custom do tenant.
- `user_roles(membership_id, role_id)` substitui gradualmente `users.role_id` único.
- Platform roles (`platform_super_admin`, …) com `scope=platform`, `tenant_id IS NULL`.

### 3.14 TenantInvitation

email, tenant_id, role_codes[], token_hash, expires_at, accepted_at, invited_by, status.

### 3.15 SupportSession / ImpersonationSession

| Campo | SupportSession | ImpersonationSession |
|-------|----------------|----------------------|
| operator_global_user_id | sim | sim |
| target_tenant_id | sim | sim |
| target_membership_id | opcional | sim |
| reason | obrigatório | obrigatório |
| ticket_ref | obrigatório | recomendado |
| started_at / ends_at / ended_at | sim | sim |
| max_duration_minutes | sim | sim |
| consent_policy_code | sim | sim |
| banner_acknowledged | sim | sim |

**Atualização Fase 2.2:** as tabelas implementadas incluem `status` em:
- `support_sessions` (`active|ended|expired`)
- `impersonation_sessions` (`active|ended|expired`)

**Append-only audit** ligada a cada acção durante a sessão.

### 3.16 AuditLog (evolução)

Adicionar: `tenant_id` (nullable para eventos platform), `actor_global_user_id`, `impersonation_session_id`, `request_id`, `ip`, `user_agent`.  
Manter tabela actual + backfill `tenant_id` via user quando possível.  
**Retenção:** configurável; mínimo legal; sem update de `old_values`/`new_values` após insert (imutable policy na app).

### 3.17 TenantProvisioningJob

| Campo | Notas |
|-------|--------|
| id | UUID |
| tenant_id | FK |
| status | `queued`\|`running`\|`succeeded`\|`failed`\|`dead` |
| step | varchar |
| attempt | int |
| idempotency_key | UK |
| error | text |
| payload / result | jsonb |
| created_at / updated_at / finished_at | |

### 3.18 TenantMigrationStatus

Para cutover FGLC e futuros imports: `tenant_id`, `phase`, `status`, `checksums` jsonb, `started_at`, `finished_at`, `notes`.

### 3.19 (Opcional D) TenantDatabaseBinding

`tenant_id`, `engine_url_secret_ref`, `isolation_mode` (`shared`\|`dedicated`), `status`.

---

## 4. Relação com tabelas existentes

| Existente | Acção |
|-----------|--------|
| `tenants` | Estender (`status`, `public_id`, …) |
| `users` | Fase compat: mapear 1:1 → `global_users` + `memberships`; depois deprecar login directo |
| `company_settings` | Continua settings/branding por tenant |
| `roles`/`permissions` | Estender com `tenant_id` nullable |
| Domínio RE/CRM/Finance/Workflow | Adicionar `tenant_id` NOT NULL + backfill FGLC + uniques compostos |
| `audit_logs` | + `tenant_id` |

---

## 5. Regras de retenção (resumo)

| Entidade | Soft delete | Retenção pós-TERMINATED |
|----------|-------------|-------------------------|
| Tenant | sim | metadados N anos; dados domínio conforme contrato |
| Memberships | disable > soft | |
| Invitations | hard após expiry | |
| Provisioning jobs | soft/arquivo | 90–365 dias |
| Audit / status history | **não** soft | retenção longa / imutável |
| Uploads | GC após export + grace | |

---

## 6. Utilizadores desactivados

- `membership.status=disabled` → sem acesso àquele tenant; outros memberships intactos.
- `global_users.is_active=false` → bloqueio total de login.
- Tokens existentes: rejeitar se membership/user inactivo; refresh também valida.

---

## 7. Isolamento dos dados FGLC

- Tenant FGLC mantém UUID determinístico actual.
- Todo o backfill de `tenant_id` usa `FGLC_TENANT_ID`.
- Client pack `fglc` permanece; outros tenants usam `generic` ou packs futuros.
- Queries e storage passam a filtrar sempre por `tenant_id` — FGLC deixa de ser “default implícito”.

---

## 8. Estratégia de IDs

| Tipo | Uso |
|------|-----|
| UUID interno | FKs, JWT `tenant_id`, storage paths |
| `tenants.slug` | DNS, headers, URLs humanas |
| `tenants.public_id` | APIs externas / facturação |
| Não expor sequências inteiras | evitar enumeração |

---

## 9. Diagrama ( Mermaid )

```mermaid
erDiagram
  GLOBAL_USERS ||--o{ TENANT_MEMBERSHIPS : has
  TENANTS ||--o{ TENANT_MEMBERSHIPS : has
  TENANTS ||--o{ TENANT_DOMAINS : has
  TENANTS ||--|| COMPANY_SETTINGS : settings
  TENANTS ||--o{ SUBSCRIPTIONS : has
  SUBSCRIPTION_PLANS ||--o{ SUBSCRIPTIONS : offers
  SUBSCRIPTION_PLANS ||--o{ PLAN_FEATURES : includes
  SUBSCRIPTION_PLANS ||--o{ PLAN_LIMITS : includes
  TENANTS ||--o{ TENANT_FEATURES : overrides
  TENANTS ||--o{ TENANT_USAGE : meters
  TENANTS ||--o{ TENANT_STATUS_HISTORY : tracks
  TENANTS ||--o{ TENANT_PROVISIONING_JOBS : provisions
  TENANT_MEMBERSHIPS ||--o{ USER_ROLES : grants
  ROLES ||--o{ USER_ROLES : assigned
  ROLES ||--o{ ROLE_PERMISSIONS : has
  PERMISSIONS ||--o{ ROLE_PERMISSIONS : granted
  GLOBAL_USERS ||--o{ SUPPORT_SESSIONS : operates
  TENANTS ||--o{ SUPPORT_SESSIONS : target
  TENANTS ||--o{ AUDIT_LOGS : scoped
```
