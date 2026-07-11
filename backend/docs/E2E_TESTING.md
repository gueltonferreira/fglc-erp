# Testes E2E seguros — FGLC ERP

## Princípio

**Nunca** executar scripts E2E destrutivos na base operacional principal (`fglc_erp`).

Scripts afectados:
- `scripts/e2e_gis_erp_validation.py`
- `scripts/e2e_sale_workflow.py`

Ambos verificam o ambiente **antes** de criar leads, lotes, pagamentos ou transições de workflow.

## Execução recomendada (automática)

Cria uma base efémera, executa os testes e elimina a base no final:

```bash
cd backend
PYTHONPATH=. python scripts/run_e2e_safe.py
```

Fluxo:
1. `fglc_erp_e2e_<id>` é criada em PostgreSQL
2. Migrações Alembic + `seed_rbac` + `seed_demo`
3. Scripts E2E executam apenas na base efémera
4. Base efémera é eliminada (`DROP DATABASE`)
5. A base `fglc_erp` **não é alterada**

## Base dedicada permanente (CI / dev)

```bash
# Criar base dedicada uma vez
psql -U fglc -h localhost -c "CREATE DATABASE fglc_erp_test;"

export E2E_DATABASE_URL=postgresql+asyncpg://fglc:fglc_secret@localhost:5432/fglc_erp_test
cd backend
PYTHONPATH=. alembic upgrade head
PYTHONPATH=. python -m app.scripts.seed_rbac
PYTHONPATH=. python -m app.scripts.seed_demo

# Executar E2E sem recriar base
PYTHONPATH=. python scripts/run_e2e_safe.py --skip-provision
```

## Bloqueio automático

Se tentar executar um script E2E directamente contra `fglc_erp`:

```bash
PYTHONPATH=. python scripts/e2e_gis_erp_validation.py
```

Resultado:
```
ABORTO: testes E2E não podem alterar a base principal 'fglc_erp'.
```

## Variáveis de ambiente

| Variável | Descrição |
|----------|-----------|
| `DATABASE_URL` | URL da base (usada para criar efémera; **não** usada directamente pelos E2E se protegida) |
| `E2E_DATABASE_URL` | Base dedicada para E2E (tem prioridade) |
| `APP_ENV` | `production` bloqueia E2E destrutivos |
| `E2E_ADMIN_DATABASE_URL` | Ligação com privilégio `CREATEDB` apenas para criar/eliminar bases efémeras (default local: `fjinvestimentos@localhost`) |

## Testes unitários / integração (pytest)

Os testes `pytest` em `backend/tests/` usam transacções de teste ou dados isolados.
Para regressão sem mutações E2E:

```bash
cd backend
.venv/bin/pytest tests/test_gis_map.py tests/test_gis_import.py -q
```

## Verificação de que a base principal está intacta

Após `run_e2e_safe.py`, confirmar que apenas bases efémeras foram usadas:

```bash
psql -U fglc -h localhost -c "SELECT datname FROM pg_database WHERE datname LIKE 'fglc_erp_e2e_%';"
# Deve retornar 0 linhas após execução bem-sucedida
```
