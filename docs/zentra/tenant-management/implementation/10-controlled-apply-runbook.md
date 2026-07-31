# 10 — Controlled Apply Runbook (Phase 3.4)

> Fluxo de controlo pronto. **Não executar Apply live** nesta fase.

## CLI

```bash
cd backend
python -m app.modules.commercial_backfill.cli prepare
python -m app.modules.commercial_backfill.cli confirm \
  'APPLY-FGLC-COMMERCIAL-BACKFILL' \
  'I-UNDERSTAND-THIS-WRITES-TENANT-ID' \
  operator-name
python -m app.modules.commercial_backfill.cli start 5
python -m app.modules.commercial_backfill.cli pause
python -m app.modules.commercial_backfill.cli resume 5
python -m app.modules.commercial_backfill.cli rollback "reason"
python -m app.modules.commercial_backfill.cli status
python -m app.modules.commercial_backfill.cli verify
```

`start` / `resume` correm **rehearsal** (sem UPDATE). Live permanece bloqueado.

## API

Prefixo: `/api/v1/platform/migrations/fglc-commercial-backfill`

| Método | Path | Notas |
|--------|------|-------|
| POST | `/controlled/prepare` | Plano + session |
| POST | `/controlled/confirm` | Body: `phrase`, `phrase_2`, `operator` |
| POST | `/controlled/start` | Rehearsal; `force_live` → 403 |
| POST | `/controlled/pause` | |
| POST | `/controlled/resume` | Continua rehearsal |
| POST | `/controlled/rollback` | Valida path; sem writes |
| GET | `/controlled/status` | |
| POST | `/controlled/verify` | Gates de segurança |
| POST | `/execute-apply` | **403** (até 3.5) |

Permissão: `PLATFORM_TENANTS_MANAGE`.

## Checklist pré-3.5

- [ ] Backup certificado  
- [ ] Schema `tenant_id` nullable preparado em staging  
- [ ] Dry-run + orphan GO revalidado  
- [ ] Janela de staging acordada  
- [ ] Dual confirmation operador + testemunha  
- [ ] `TENANT_ENFORCEMENT` ainda OFF até pós-verify

## Abort

Qualquer falha de integrity no rehearsal → `failed` + rollback rehearsal.  
Live nunca arranca em 3.4.
