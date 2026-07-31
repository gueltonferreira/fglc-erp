# 09 — Commercial Backfill Rollback (Phase 3.3)

**Estado do journal:** preparado, **não executado** (nada a reverter ainda).

## Estratégia futura (3.4+)

1. Parar apply  
2. Rollback da transação aberta  
3. Reverter batches concluídos do mais recente ao mais antigo  
4. `SET tenant_id = NULL` **apenas** em linhas carimbadas pelo run de apply  
5. Revalidar checksum de integridade (= pré-apply)  
6. Manter `TENANT_ENFORCEMENT=off`

## O que o journal documenta

- Lista de tabelas com `projected_rows > 0`
- Acção reversível por tabela
- Checksum de integridade no momento do `prepare-apply`
- `executed=false`, `persisted_to_db=false`

## CLI / API

```bash
python -m app.modules.commercial_backfill.cli rollback-status
```

`GET /rollback-status`

`RollbackManager.execute_rollback()` → **blocked** em 3.3.
