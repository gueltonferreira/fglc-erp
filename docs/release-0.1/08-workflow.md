# Feature 08 — Workflow (Release 0.1)

## Objetivo
Orquestrar o ciclo de vida da venda de lote com guards, effects e auditoria de transições.

## Estados (path principal)
`lead` → `qualified` → `visit_scheduled` → `reservation` → `entrada_recebida` → `contract_signed` → `in_payment` → `paid_off` → `lot_delivered` → `duat_issued` → `completed`

## API
- `GET /api/v1/workflow/sales`
- `POST /api/v1/workflow/sales/{id}/transition`
- `GET /api/v1/workflow/sales/{id}/allowed-transitions`

## Interface
- `WorkflowPanel` — transições e timeline
- `SaleProgressStepper` — progresso visual

## Auditoria
Todas as transições: `workflow.transition` em `audit_logs`.

## Testes
`backend/tests/test_release_workflow.py`, `backend/tests/test_workflow_state_machine.py`, `backend/tests/test_sale_guards.py`
