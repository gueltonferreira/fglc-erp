# 08a — Manual Mapping Runbook (Phase 3.2A)

Nesta base: **0** registos em `MANUAL_MAPPING_REQUIRED`.

## Quando usar

Se uma futura classificação produzir `strategy=MANUAL_MAPPING_REQUIRED`:

1. Exportar:
   ```bash
   .venv/bin/python -m app.modules.commercial_backfill.cli orphans
   .venv/bin/python -m app.modules.commercial_backfill.cli orphans-export
   ```
   ou `GET /orphans/export?format=csv`

2. Preencher campos: `proposed_tenant_id`, `reviewer`, `reviewed_at`, `decision`, `notes`

3. **Não** aplicar automaticamente — importação só em fase futura dedicada

## Schema do export

| Campo | Descrição |
|-------|-----------|
| table_name | Tabela |
| record_id | UUID |
| current_relationship | Relação em falta |
| proposed_tenant_id | Proposta (pode ser null) |
| evidence | Metadados sanitizados |
| reason | Causa técnica |
| reviewer / reviewed_at / decision / notes | Preenchimento humano |
| checksum | Integridade da linha |
| status | `pending` até revisão |

## Proibições

- Sem passwords/tokens/PII completo no export  
- Sem endpoint que aplique mapping nesta fase (`POST /orphans/resolve` → 403)
