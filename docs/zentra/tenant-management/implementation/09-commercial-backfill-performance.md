# 09 — Commercial Backfill Performance (Phase 3.3)

## Modelo de estimativa

| Parâmetro | Valor |
|-----------|-------|
| Rows baseline | 20 263 |
| Batch size default | 500 |
| ms / row | 5.0 |
| ms / batch overhead | 50.0 |

## Resultados típicos (dev)

| Métrica | Valor |
|---------|-------|
| Batches agregados | 41 |
| Duração estimada | ~103 s (~1.7 min) |
| Checkpoints (por tabela) | ~64 |

## Notas

- Modelo conservador para UPDATEs com joins profundos  
- Não inclui tempo de migration de schema (coluna `tenant_id`) — fora de 3.3  
- Simulação não mede I/O real; apenas valida o plano

## Ajuste

```env
COMMERCIAL_BACKFILL_BATCH_SIZE=500
```
