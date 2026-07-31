# 11 — GO/NO-GO Runbook (Phase 3.5)

## Executar preflight

```bash
cd backend
# flags operacionais (quando certificados):
# export COMMERCIAL_BACKFILL_BACKUP_CERTIFIED=true
# export COMMERCIAL_BACKFILL_STAGING_WINDOW_APPROVED=true

python -m app.modules.commercial_backfill.cli go-nogo
```

Exit code: `0` = GO · `1` = NO-GO.

## Interpretação

| Campo | Significado |
|-------|-------------|
| `decision` | GO / NO-GO |
| `blocker_count` | >0 ⇒ Apply **proibido** |
| `ready_for_production_apply` | true só sem bloqueadores |
| `apply_permitted` | **sempre false** em 3.5 |
| `risks` | avisos não bloqueantes |

## Checklist antes de pedir GO

- [ ] Schema `tenant_id` nullable aplicado (staging validado)
- [ ] Backup certificado
- [ ] Janela de manutenção aprovada
- [ ] Dry-run + orphans revalidados
- [ ] Dual confirmation operadores definidos
- [ ] Plano de monitorização ativo
- [ ] `TENANT_ENFORCEMENT=off` confirmado

## Abort

Qualquer bloqueador ⇒ **não** iniciar execução. Corrigir e re-correr `go-nogo`.
