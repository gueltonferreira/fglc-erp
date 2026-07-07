# Feature 07 — Recibo (Release 0.1)

## Objetivo
Emitir recibo automaticamente ao registar qualquer pagamento.

## API
- `GET /api/v1/receipts` — listagem
- `GET /api/v1/receipts/{id}` — detalhe

## Interface
- `/receipts` — lista de recibos emitidos
- Notificação com número do recibo após pagamento

## Auditoria
| Acção | Evento |
|-------|--------|
| Emitir | `receipt.issue` |

## Testes
`backend/tests/test_release_receipt.py`
