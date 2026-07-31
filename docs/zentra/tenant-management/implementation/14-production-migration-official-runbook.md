# RUNBOOK OFICIAL — Migração Comercial FGLC (tenant_id) em Produção

**Documento:** Runbook Oficial da Migração para Produção  
**Versão:** 1.1  
**Data:** 2026-07-31  
**Âmbito:** preenchimento controlado de `tenant_id` nas tabelas comerciais FGLC  
**Runtime oficial:** `OfficialBackfillRuntime` · entrypoint `python -m app.modules.commercial_backfill.runtime.cli`  
**Estado do sistema (pré-execução):** GO · Dress Rehearsal PASS · Runtime ÚNICO · Rollback/Resume/Checkpoints alinhados · Produção não alterada  

> **ESTE DOCUMENTO NÃO AUTORIZA EXECUÇÃO AUTOMÁTICA.**  
> A migração só ocorre após assinaturas operacionais e na janela aprovada.  
> Até lá: **não** executar Apply em produção · **não** alterar passwords · **não** alterar branding · `TENANT_ENFORCEMENT` permanece **OFF** até à secção 12.

**Tenant canónico FGLC:** `a0000000-0000-4000-8000-0000000000f1` (slug `fglc`)  
**Baseline selada (activação):** `0c43a9f`  
**Frases de confirmação dual:**
1. `APPLY-FGLC-COMMERCIAL-BACKFILL`
2. `I-UNDERSTAND-THIS-WRITES-TENANT-ID`

---

## 1. Pré-requisitos

### 1.1 Técnicos (obrigatórios)

| # | Pré-requisito | Verificação |
|---|---------------|-------------|
| 1 | Fase 3.1–3.7 concluídas | Docs `07`–`13` |
| 2 | GO/NO-GO técnico = **GO** (0 blockers) | `python -m app.modules.commercial_backfill.cli go-nogo` |
| 3 | Schema `tenant_id` nullable presente (Alembic **043**) | `\d lots` → coluna `tenant_id` |
| 4 | Dress rehearsal PASS em clone | `implementation/13-dress-rehearsal.md` |
| 5 | Rollback / Resume validados no rehearsal | Relatório JSON dress rehearsal |
| 6 | `TENANT_ENFORCEMENT=off` | Config / health |
| 7 | `COMMERCIAL_BACKFILL_ALLOW_APPLY` ainda bloqueado até unlock explícito na janela | Flag hard-gated até execução |
| 8 | Acesso de operador com `PLATFORM_TENANTS_MANAGE` | Login plataforma |
| 9 | Acesso DBA para backup / restore | Credenciais admin Postgres |
| 10 | Relógio / NTP sincronizado nos nós | Ops check |

### 1.2 Operacionais (obrigatórios — gates de execução)

| # | Pré-requisito | Flag / evidência |
|---|---------------|------------------|
| 1 | Backup certificado | `COMMERCIAL_BACKFILL_BACKUP_CERTIFIED=true` + ticket de backup |
| 2 | Janela de manutenção aprovada | `COMMERCIAL_BACKFILL_STAGING_WINDOW_APPROVED=true` + aprovação escrita |
| 3 | Dois operadores (executor + testemunha) | Nomes no log da janela |
| 4 | Canal de comunicação (Slack/telefone) aberto | Bridge ops |
| 5 | Plano de rollback ensaiado e compreendido | Secções 9–10 |
| 6 | Freeze de deploys durante a janela | CI/CD pause |

### 1.3 Proibições absolutas durante a migração

- Não alterar passwords de utilizadores  
- Não alterar branding / company settings  
- Não activar `TENANT_ENFORCEMENT` **antes** das validações pós-Apply (secção 12)  
- Não correr Apply fora da janela  
- Não saltar dual confirmation  
- Não executar em base que não seja a produção alvo aprovada (nem dress-rehearsal por engano)

---

## 2. Backup completo

### 2.1 Antes de qualquer write

1. Anunciar freeze de escrita de schema/deploys.  
2. Executar backup **físico ou lógico completo** da base de produção (inclui WAL se aplicável).  
3. Validar restauro de amostra (ou `pg_restore --list` + checksum do artefacto).  
4. Registar: caminho do dump, tamanho, checksum SHA-256, hora UTC, operador.  
5. Só então definir `COMMERCIAL_BACKFILL_BACKUP_CERTIFIED=true` no ambiente de produção.

### 2.2 Comandos de referência (adaptar host/creds de produção)

```bash
# Exemplo lógico (Postgres) — SUBSTITUIR host/user/db de PRODUÇÃO
export PGPASSWORD='***'
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
BACKUP_DIR=/secure/backups/fglc-commercial-backfill
mkdir -p "$BACKUP_DIR"

pg_dump -Fc -h "$PGHOST" -U "$PGUSER" -d "$PGDATABASE" \
  -f "$BACKUP_DIR/fglc_prod_pre_backfill_${STAMP}.dump"

sha256sum "$BACKUP_DIR/fglc_prod_pre_backfill_${STAMP}.dump" \
  | tee "$BACKUP_DIR/fglc_prod_pre_backfill_${STAMP}.sha256"

# Validação mínima do artefacto
pg_restore -l "$BACKUP_DIR/fglc_prod_pre_backfill_${STAMP}.dump" | head
```

### 2.3 Critério de aceitação do backup

- Artefacto completo e legível  
- Checksum registado  
- Tempo de restauro estimado conhecido  
- Aprovação DBA + operador no ticket da janela

---

## 3. Ordem exacta dos comandos

> **Entrypoint oficial único:**  
> `python -m app.modules.commercial_backfill.runtime.cli`  
> Runtime: `OfficialBackfillRuntime` (Apply + Rollback + Resume + Checkpoints).  
> **Não** usar `dress_rehearsal.cli` contra produção.  
> Executar **nesta ordem**. Não inverter. Não paralelizar passos de write.

### Fase A — Pré-voo (read-only)

```bash
cd /opt/zentra/platform/backend   # ou path de produção equivalente

# A1. Enforcement OFF
# Confirmar TENANT_ENFORCEMENT=off no .env / secrets

# A2. GO/NO-GO
python -m app.modules.commercial_backfill.cli go-nogo
# Esperado: decision=GO, blocker_count=0

# A3. Relatório GO
python -m app.modules.commercial_backfill.cli go-nogo-report

# A4. Dry-run + orphans (read-only)
python -m app.modules.commercial_backfill.cli dry-run
python -m app.modules.commercial_backfill.cli orphans

# A5. Status do runtime oficial (sem writes)
python -m app.modules.commercial_backfill.runtime.cli status
python -m app.modules.commercial_backfill.runtime.cli steps
```

### Fase B — Unlock operacional (só na janela)

```bash
# B1–B2. Secrets / env de PRODUÇÃO (não commitar):
#   COMMERCIAL_BACKFILL_BACKUP_CERTIFIED=true
#   COMMERCIAL_BACKFILL_STAGING_WINDOW_APPROVED=true
#   COMMERCIAL_BACKFILL_ALLOW_APPLY=true
#
# Estes três + GO + TENANT_ENFORCEMENT=off abrem OperationalExecutionGate
# para o runtime oficial. Default em código/config continua false.
```

### Fase C — Confirmação dual + Apply (runtime oficial)

```bash
# C1. Dual confirmation (mesmo runtime)
python -m app.modules.commercial_backfill.runtime.cli confirm \
  'APPLY-FGLC-COMMERCIAL-BACKFILL' \
  'I-UNDERSTAND-THIS-WRITES-TENANT-ID' \
  'operator-name' \
  production

# C2. Apply live (DATABASE_URL de produção; modo production)
python -m app.modules.commercial_backfill.runtime.cli apply production

# C3. Acompanhar checkpoints
python -m app.modules.commercial_backfill.runtime.cli status
```

### Fase D — Pós-Apply imediato

```bash
# D1. ANALYZE (também feito pelo runtime após rehearsal; em prod confirmar)
# psql: ANALYZE;

# D2. Validações pós (secção 7)
# D3. Remover unlock: COMMERCIAL_BACKFILL_ALLOW_APPLY=false
# D4. Só depois: secção 12 (enforcement)
```

### Fase E — Interrupção / resume / rollback (mesmo runtime)

```bash
python -m app.modules.commercial_backfill.runtime.cli pause
# ... corrigir causa ...
python -m app.modules.commercial_backfill.runtime.cli resume production
# ou:
python -m app.modules.commercial_backfill.runtime.cli rollback production
```

---

## 4. Janela de manutenção

| Item | Valor recomendado |
|------|-------------------|
| Duração estimada Apply | ~2–5 min dados + margem (modelo ~103 s @ 20 263 rows; reservar **≥ 60 min** de janela) |
| Buffer operacional | +30 min para validação e decisão GO/NO-GO pós |
| Buffer rollback | +30 min |
| **Janela total sugerida** | **2 horas** |
| Tipo | Manutenção com freeze de deploys; preferir baixa carga comercial |
| Comunicação | Aviso T-24h e T-1h aos stakeholders FGLC |
| Abort deadline | Se Apply não iniciar até T+15 min da janela → abortar e remarcar |

**Durante a janela:** apenas operadores autorizados; sem merges; sem jobs de seed; sem imports massivos.

---

## 5. Validações antes da migração

Checklist (todos devem ser ✅):

- [ ] `go-nogo` → **GO**, `blocker_count=0`  
- [ ] `operational_gate`: backup + staging certificados  
- [ ] Backup completo + checksum  
- [ ] Dress rehearsal report = SUCESSO (recente e com o mesmo schema 043)  
- [ ] `TENANT_ENFORCEMENT=off`  
- [ ] Contagens baseline capturadas:

```sql
SELECT COUNT(*) AS lots FROM lots;
SELECT COUNT(*) AS lots_filled FROM lots WHERE tenant_id IS NOT NULL;  -- esperado 0 pré-apply
SELECT COALESCE(SUM(amount_paid),0) AS paid FROM payments;
SELECT COUNT(*) AS users FROM users;
SELECT COUNT(*) AS documents FROM documents;
SELECT COUNT(*) AS contracts FROM contracts;
```

- [ ] Passwords fingerprint / sample login smoke (sem alterar passwords)  
- [ ] Branding/company settings intactos (sem alteração planeada)  
- [ ] Dual confirmation frases confirmadas em voz alta com a testemunha  

**STOP** se qualquer item falhar.

---

## 6. Execução do Apply

### 6.1 Princípios

- **Runtime único:** `OfficialBackfillRuntime` via  
  `python -m app.modules.commercial_backfill.runtime.cli`  
- Escrever **apenas** `tenant_id` (nullable → preenchido onde derivável)  
- Não tocar `hashed_password`, branding, roles de login legado  
- Ordem: `APPLY_STEPS` em `runtime/apply_sql.py` (lots → … → audit_logs)  
- `audit_logs` com `entity_name = business_invariant` → **SAFE_EXCLUSION** (permanecem NULL)  
- Órfãos AUTO_RESOLVABLE → regras alternativas 3.2A (owner/user/entity)  
- Checkpoints: `RuntimeCheckpointStore` (`uploads/commercial_backfill_runtime/checkpoint.json`)  

### 6.2 Sequência operacional

1. Anunciar “Apply START” no canal ops (UTC).  
2. `runtime.cli confirm` (secção 3 Fase C).  
3. `runtime.cli apply production` com monitorização de `runtime.cli status`.  
4. Em erro: `runtime.cli pause` → avaliar secção 9.  
5. Em sucesso: anunciar “Apply COMPLETE”, `ALLOW_APPLY=false`, passar à secção 7.  

### 6.3 Métricas a observar durante execução

- `rows_updated` / `null_before` → `null_after` por tabela  
- tempo por step  
- erros SQL / locks  
- checksum de integridade financeira (não deve mudar)

---

## 7. Validações pós-migração

Executar **antes** de activar enforcement.

### 7.1 Integridade referencial

```sql
-- lots alinhados com developments
SELECT COUNT(*) AS mismatches
FROM lots l
JOIN developments d ON d.id = l.development_id
WHERE l.tenant_id IS NOT NULL
  AND d.tenant_id IS NOT NULL
  AND l.tenant_id IS DISTINCT FROM d.tenant_id;
-- esperado: 0
```

### 7.2 Financeiro

```sql
SELECT COALESCE(SUM(amount_paid),0) FROM payments;
-- deve = baseline pré-migração
```

### 7.3 Documental / comercial

```sql
SELECT COUNT(*) FROM documents;
SELECT COUNT(*) FROM contracts;
SELECT COUNT(*) FROM receipts;
-- iguais ao baseline
```

### 7.4 Autenticação

```sql
SELECT COUNT(*) FROM users;
SELECT COUNT(*) FROM users
WHERE hashed_password IS NOT NULL AND hashed_password <> '';
```

- Smoke login FGLC (credencial de teste/ops **sem** reset de password)  
- Confirmar que hashes não mudaram vs fingerprint pré  

### 7.5 Preenchimento

```sql
SELECT COUNT(*) FROM lots WHERE tenant_id IS NULL;           -- esperado 0 (grafo intacto)
SELECT COUNT(*) FROM contracts WHERE tenant_id IS NULL;      -- esperado 0
SELECT COUNT(*) FROM payments WHERE tenant_id IS NULL;       -- esperado 0
SELECT COUNT(*) FROM audit_logs WHERE tenant_id IS NULL
  AND COALESCE(entity_name,'') = 'business_invariant';     -- exclusões esperadas
```

### 7.6 Performance

- Latência p95 das APIs críticas (login, listagens lotes/contratos) dentro da baseline ± margem acordada  
- Sem deadlocks / sem fila anómala de locks  

---

## 8. Critérios de sucesso

A migração é **SUCESSO** somente se **todos** forem verdadeiros:

1. Apply completou todos os steps sem erro não tratado  
2. Mismatches referenciais críticos = **0**  
3. Somas financeiras = baseline  
4. Contagens docs/contracts/receipts/users = baseline  
5. Passwords / branding inalterados  
6. Core tables (`lots`, `contracts`, `payments`, `receipts`, `reservations`) sem NULL inesperado  
7. `TENANT_ENFORCEMENT` ainda **off** neste momento (activação é passo separado)  
8. Relatório pós-migração arquivado com checksums  
9. Operador + testemunha assinam “SUCESSO” no ticket  

---

## 9. Critérios de rollback

Iniciar rollback **imediatamente** se qualquer um ocorrer:

| Severidade | Condição |
|------------|----------|
| Crítico | Erro SQL / corrupção / mismatch referencial > 0 em tabelas core |
| Crítico | Soma `payments.amount_paid` ≠ baseline |
| Crítico | Contagem de users / password fingerprint alterada |
| Crítico | Timeout / locks que impeçam conclusão dentro da janela |
| Alto | Integridade documental divergente |
| Alto | Apply interrompido sem checkpoint retomável confiável |
| Alto | Dúvida de operador sobre estado inconsistente |

**Regra:** na dúvida, **rollback**. Remarcar janela.

---

## 10. Procedimento de rollback

### 10.1 Objectivo

Reverter fills de `tenant_id` introduzidos por **este** Apply nas tabelas do backfill comercial, restaurando NULL onde estavam NULL, sem apagar dados de negócio.

### 10.2 Passos

1. `python -m app.modules.commercial_backfill.runtime.cli pause`  
2. Anunciar “ROLLBACK START”.  
3. Manter `TENANT_ENFORCEMENT=off` e `COMMERCIAL_BACKFILL_ALLOW_APPLY=true` apenas o necessário para o gate de rollback.  
4. Executar o **mesmo runtime**:

```bash
python -m app.modules.commercial_backfill.runtime.cli rollback production
```

   Isto aplica `UPDATE … SET tenant_id = NULL` nas tabelas de `APPLY_STEPS` (ordem inversa).  
   **NÃO** limpa `developments` / `clients` / `users` que já tinham tenant_id antes.

5. Ou restauro do backup pré-Apply se a reversão lógica for insuficiente / duvidosa.  
6. Revalidar baselines (financeiro, users, docs).  
7. `go-nogo` → documentar FALHA da janela; `ALLOW_APPLY=false`.  
8. Abrir post-mortem; **não** reintentar na mesma janela sem causa-raiz.

### 10.3 Critério de rollback bem-sucedido

- Tabelas do Apply com `tenant_id` de volta a NULL (como pré-migração)  
- Baselines financeiros/auth/docs iguais  
- Produção estável com enforcement **off**

---

## 11. Procedimento de resume

Usar resume **apenas** se:

- Apply foi **pausado** de forma limpa  
- Último checkpoint é válido  
- Integridade até ao checkpoint = OK  
- Causa da pausa está resolvida  
- Ainda dentro da janela de manutenção  

### Passos

1. `python -m app.modules.commercial_backfill.runtime.cli status`  
   (confirmar `next_step_index` / checkpoint)  
2. Revalidar integridade parcial.  
3. Retomar com o **mesmo runtime**:

```bash
python -m app.modules.commercial_backfill.runtime.cli resume production
```

4. O resume continua a partir de `RuntimeCheckpointStore.next_step_index` — **não** reaplica steps concluídos.  
5. Se integrity drift vs checkpoint → **rollback** (secção 10), não resume.  

---

## 12. Ativação do `TENANT_ENFORCEMENT`

> **Só depois** do SUCESSO da secção 8 e com janela ainda aberta ou janela dedicada de enforcement.

### 12.1 Sequência recomendada

1. Confirmar SUCESSO Apply + validações pós.  
2. Manter observação 30–60 min com enforcement **off** (smoke operacional).  
3. Activar **soft** (se suportado) → monitorizar rejeições / logs.  
4. Só então considerar **hard** em produção, conforme runbook de enforcement (`04-enforcement-*`).  
5. Nunca activar hard no mesmo segundo do Apply sem smoke.  

### 12.2 Rollback de enforcement

- Reverter flag para `off` imediatamente se login FGLC ou APIs críticas falharem  
- Apply de dados **não** precisa ser revertido só por falha de enforcement (avaliar caso a caso)

---

## 13. Plano de monitorização — primeiras 24 horas

| Frequência | Acção |
|------------|--------|
| Contínuo | Alertas de erro 5xx, latência p95, deadlocks |
| 0–2 h | Cada 15 min: health, login FGLC, contagens pagamentos do dia, mismatches lots/dev |
| 2–8 h | Cada 30 min: filas, jobs, receipts/settlements |
| 8–24 h | Cada 2 h: relatório resumido ops |
| Qualquer momento | Se financeiro divergir ou mismatch referencial → incidente P1 + avaliar rollback enforcement / dados |

**Dashboards:** API health · DB locks · `tenant_id` null rates core · login success rate · payment posting  

**On-call:** DBA + backend + comercial FGLC contact.

---

## 14. Plano de monitorização — primeiros 7 dias

| Dia | Foco |
|-----|------|
| D1 | Relatório 24 h; confirmar enforcement (se activado) estável |
| D2–D3 | Tendência de erros multi-tenant; imports; settlements/receipts |
| D4–D5 | Auditoria amostral de 50 contratos/pagamentos (tenant correcto) |
| D6 | Revisar SAFE_EXCLUSION (`audit_logs` invariants) — sem backfill forçado |
| D7 | Relatório de fecho da semana: GO operacional / lições / follow-ups |

**Reunião de fecho (D7):** decidir se hard enforcement permanece; abrir tickets para gaps residuais (ex.: alt-derivation edge cases).

---

## Anexos

### A. Contactos (preencher na janela)

| Papel | Nome | Contacto |
|-------|------|----------|
| Executor | | |
| Testemunha | | |
| DBA | | |
| Produto FGLC | | |
| On-call | | |

### B. Referências internas

- GO/NO-GO: `implementation/11-go-nogo-preflight.md`  
- Blockers eliminados: `implementation/12-blocker-elimination.md`  
- Dress rehearsal: `implementation/13-dress-rehearsal.md`  
- Controlled apply: `implementation/10-controlled-apply-*.md`  
- Migration overview: `10-fglc-migration.md`  

### C. Declaração final pré-execução

> Sem backup certificado, janela aprovada, dual confirmation e checklist da secção 5 completa, **é proibido** iniciar o Apply em produção.

### D. Runtime oficial (único)

| Componente | Entrypoint / classe |
|------------|---------------------|
| Apply | `runtime.cli apply production` → `OfficialBackfillRuntime` |
| Rollback | `runtime.cli rollback production` → mesmo runtime |
| Resume | `runtime.cli resume production` → mesmo runtime |
| Checkpoints | `RuntimeCheckpointStore` (`uploads/commercial_backfill_runtime/checkpoint.json`) |
| SQL | `runtime/apply_sql.py` (`APPLY_STEPS` / `ROLLBACK_TABLES`) |
| Dress rehearsal | wrapper do **mesmo** runtime em modo `rehearsal` (clone `*_dress_rehearsal` only) |

Caminhos `apply/engine`, `controlled` e `dress_rehearsal.cli` **não** são o Apply de produção.

---

**Fim do Runbook Oficial.**  
**Nenhuma operação de produção foi executada pela criação/atualização deste documento.**
