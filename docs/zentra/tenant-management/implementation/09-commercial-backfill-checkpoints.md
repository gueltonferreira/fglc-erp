# 09 — Commercial Backfill Checkpoints (Phase 3.3)

Checkpoints são **planos in-memory** (sem tabela de persistência nesta fase).

## Estrutura de um slot

| Campo | Descrição |
|-------|-----------|
| checkpoint_id | `cp-00001` … |
| table_name | Tabela alvo |
| batch_index / offset / limit | Janela do batch |
| status | `planned` \| `simulated` |
| checksum_before/after | Em simulação: iguais |

## Resume

`ResumeEngine` calcula o primeiro checkpoint `planned` como cursor.  
`can_resume_in_phase_3_3=false` — execução só em 3.4.

## Observação

O número de checkpoints (por tabela) pode exceder `ceil(total_rows/batch_size)` agregado, porque cada tabela gera os seus batches independentemente.
