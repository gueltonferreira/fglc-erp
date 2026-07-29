# 05 — Autenticação e Autorização (RBAC)

> Fase 1 · Blueprint  
> Base: `security.py`, `auth.py`, `permissions.py`, `data_scope.py`, `PLATFORM_*` permissions

---

## 1. Objectivos

- Separar **Platform principals** de **Tenant principals**.
- Permitir **multi-tenant membership**.
- Manter compatibilidade com login FGLC actual durante migração.
- Auditar impersonation/suporte.

---

## 2. Fluxos de login

### 2.1 Platform Super Admin / Operations / Support / Billing / Auditor

1. Host: `admin.zentra.app` (ou path `/platform`).
2. Autentica `global_user` com platform role.
3. JWT: `scope=platform`, **sem** `tenant_id` de cliente (ou `tenant_id=null`).
4. UI: consola Zentra apenas.

### 2.2 Administrador / utilizador de tenant

1. Host do tenant (subdomínio/custom) ou header em dev.
2. Login email+password → se 1 membership: token com esse `tenant_id`.
3. Se N memberships: token temporário `scope=select_tenant` **ou** resposta `memberships[]` + `POST /auth/switch-tenant`.
4. Enforce `must_change_password` (já existe) → ecrã dedicado.

### 2.3 Recuperação de password

- Token de one-time com TTL curto, amarrado a `global_user_id` (+ tenant branding no email).
- Rate limit por email/IP.
- Audit `auth.password_reset_*`.

### 2.4 MFA (fase posterior, desenho agora)

- TOTP opcional Professional+; obrigatório Enterprise / platform roles.
- Backup codes; step-up para impersonation e terminate.

---

## 3. Sessões, refresh e revogação

| Mecanismo | Actual | Alvo |
|-----------|--------|------|
| Access JWT | 30 min | manter; incluir `tid`, `mid` (membership id), `scope` |
| Refresh | 7 dias, opaco JWT | refresh rotativo + store `jti`/`family` em DB para revogação |
| Logout | client-side | revoke refresh family |
| Lockout | `failed_login_attempts` / `locked_until` | manter por global_user |
| Password temporária | `must_change_password` | + flag `password_is_temporary` |

---

## 4. Impersonation e suporte

Ver doc 09. Regras auth:

- Apenas platform roles `support` / `super_admin`.
- Cria `impersonation_sessions` com TTL.
- Access token derivado contém `imp_sid`, `actor_id`, `tenant_id` alvo.
- **Não** esconder `actor_id` em audit.
- UI banner obrigatório.
- Step-up MFA recomendado.

---

## 5. Matriz de papéis

### 5.1 Global (Platform)

| Papel | Permissões (resumo) | Escopo | Limites |
|-------|---------------------|--------|---------|
| **Platform Super Admin** | Todas `platform.*` + manage tenants lifecycle | Global | Nenhum (ainda assim auditado) |
| **Platform Operations** | provision, health, jobs, config não-billing | Global | Sem terminate sem 2º aprovador (policy) |
| **Platform Support** | read tenants, start support session, limited impersonation | Global→tenant via session | Duração máx.; sem alterar billing |
| **Platform Billing** | plans, subscriptions, invoices, usage | Global | Sem impersonation de dados operacionais |
| **Platform Auditor** | read-only audit, usage, security logs | Global | Sem mutações |

Mapeamento ao código actual: estender `RoleCode.PLATFORM_ADMIN` → família de roles; permissões `PLATFORM_*` já existem parcialmente.

### 5.2 Tenant

| Papel | Permissões (resumo) | Escopo | Limites |
|-------|---------------------|--------|---------|
| **Tenant Owner** | Admin total do tenant + billing self-service + transfer ownership | Tenant | 1+ owners |
| **Tenant Administrator** | Users, roles custom, settings, branding | Tenant | Sem terminate tenant |
| **Manager** (`gerente`/`diretor`) | Comercial+finance visão empresa | Tenant | |
| **Commercial** (`comercial`) | CRM/vendas **own-data** | Tenant + own | data_scope actual |
| **Cashier** (`caixa`) | Finance tasks, receipts, cash | Tenant | |
| **Auditor** (tenant) | read reports + audit do tenant | Tenant | Sem write |
| **Custom Role** | subset de permissions do catálogo | Tenant | Não pode incluir `platform.*` |

Papéis actuais `financeiro`, `juridico`, `administrador_empreendimento` permanecem como roles de sistema clonáveis por tenant.

---

## 6. Regras de autorização

1. `platform.*` **nunca** em roles de tenant (`PLATFORM_PERMISSION_CODES` já codifica isto).
2. `is_superuser` de tenant **não** concede `platform.*` (já parcialmente em `require_permission`).
3. Own-data: manter `data_scope.py` **dentro** do tenant.
4. Entitlements de plano: negam feature mesmo com permission RBAC (`feature_code` gate).
5. Tenant suspenso: só Owner/Billing veem rotas de reactivação/pagamento.

---

## 7. Compatibilidade FGLC

Durante migração:

- Login legado `users` continua a funcionar se `auth.mode=legacy_or_global`.
- `comercial@fglc.com` etc. tornam-se memberships do tenant FGLC.
- `platform.admin@zentra.io` migra para platform principal sem portefólio FGLC por omissão.

### 7.1 Implementação Fase 2.3 (Global Identity and Membership)

**Estado:** concluída 2026-07-29 — ver `implementation/03-global-identity-membership-implementation.md`.

| Área | Implementado | Notas |
|------|--------------|-------|
| GlobalUser service | Sim | CRUD, lockout, status, soft delete |
| TenantMembership service | Sim | lifecycle, owner, access checks |
| Invitation flow | Sim | token hash, expiry, resend/revoke |
| Dual identity (`LegacyIdentityLink`) | Sim | dual-read via flag; sem backfill |
| Membership RBAC helpers | Sim | `get_effective_tenant_permissions`, `require_membership` |
| Tenant selection/switch APIs | Sim | `ALLOW_TENANT_SWITCHING=false` por defeito |
| Login global | **Não activo** | `GLOBAL_IDENTITY_LOGIN_ENABLED=false` |
| JWT claims alvo (`tid`, `mid`, `scope`) | Preparado | tokens legacy preservados |

Flags novas (env): `GLOBAL_IDENTITY_ENABLED`, `GLOBAL_IDENTITY_DUAL_READ`, `GLOBAL_IDENTITY_DUAL_WRITE`, `GLOBAL_IDENTITY_LOGIN_ENABLED`, `LEGACY_USER_FALLBACK_ENABLED`, `REQUIRE_ACTIVE_MEMBERSHIP`, `ALLOW_TENANT_SWITCHING`.
