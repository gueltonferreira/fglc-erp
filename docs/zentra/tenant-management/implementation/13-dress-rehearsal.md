# 13 — Dress Rehearsal (Phase 3.7)

**Estado:** concluída 2026-07-31  
**Ambiente:** cópia isolada `fglc_erp_dress_rehearsal` (nunca produção / nunca `fglc_erp`)

## Resultado

| Critério | Resultado |
|----------|-----------|
| Migração | **SUCESSO** |
| Rollback | **PASS** |
| Resume | **PASS** |
| Integridade | **PASS** |
| Financeiro | **PASS** |
| Autenticação | **PASS** |
| Performance | **PASS** |
| Diferenças inesperadas | **0** |
| Produção | **NÃO ALTERADA** |

## O que correu

1. Clone físico via `pg_dump`/`pg_restore` + backup pré-apply  
2. Resume drill (1/3 steps → resume resto)  
3. Rollback completo (tenant_id → NULL nas tabelas do apply)  
4. Apply integral + `ANALYZE`  
5. Validações (ref, financeiro, docs, auth, passwords, branding)  
6. Relatório JSON em `backend/uploads/dress_rehearsal_backups/`

## CLI

```bash
cd backend
python -m app.modules.commercial_backfill.dress_rehearsal.cli
```

## Garantias

- `TENANT_ENFORCEMENT=off`  
- Passwords / branding intactos  
- Base oficial `fglc_erp` sem fills  
- Live production apply ainda não iniciado
