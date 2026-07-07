# Feature 03 — Deal / Negócio (Release 0.1)

## Objetivo
Representar uma oportunidade de venda de lote como instância do workflow `sale_lot`.

## API
- `GET /api/v1/deals` — listagem de negócios (facade)
- `GET /api/v1/deals/{id}` — detalhe
- `GET /api/v1/sales` — API legada equivalente
- `GET /api/v1/sales/{id}` — detalhe com contrato e pagamentos

## Interface
- `/sales` e `/deals` — lista de negócios
- `/sales/{id}` — detalhe com stepper, workflow e contrato

## Auditoria
Transições de estado via `workflow.transition` no `WorkflowAuditAdapter`.

## Testes
`backend/tests/test_release_deal.py`, `backend/tests/test_sale_guards.py`
