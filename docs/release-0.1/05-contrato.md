# Feature 05 — Contrato (Release 0.1)

## Objetivo
Formalizar a venda com plano de pagamentos (entrada + até 6 prestações).

## API
- `POST /api/v1/sales/{workflow_id}/contract`
- `GET /api/v1/sales/{workflow_id}/contract`
- `GET /api/v1/sales/contracts/{id}/summary`
- `GET /api/v1/sales/contracts/{id}/payments`

## Interface
- `SaleContractForm` no detalhe do negócio (após reserva)

## Auditoria
| Acção | Evento |
|-------|--------|
| Criar | `contract.create` |

## Testes
`backend/tests/test_sale_contract_service.py`
