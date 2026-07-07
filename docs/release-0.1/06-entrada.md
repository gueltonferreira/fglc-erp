# Feature 06 — Entrada (Release 0.1)

## Objetivo
Registar o pagamento da entrada (prestação #0) como pré-requisito para avançar no workflow.

## API
- `POST /api/v1/sales/contracts/{contract_id}/payments/{payment_id}/pay`

## Regras
- Prestação com `installment_number = 0`
- Guard `SaleLotDownPaymentGuard` exige entrada paga antes de `contract_signed`

## Interface
- `SalePaymentDialog` no detalhe do negócio

## Auditoria
| Acção | Evento |
|-------|--------|
| Pagar prestação | `payment.pay` |

## Testes
`backend/tests/test_release_entrada.py`, `backend/tests/test_sale_contract_service.py`
