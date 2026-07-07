# Feature 04 — Reserva de Lote (Release 0.1)

## Objetivo
Bloquear um lote para um cliente durante a negociação, com registo formal e libertação ao cancelar.

## API
- `GET /api/v1/reservations`
- `GET /api/v1/reservations/{id}`
- `POST /api/v1/reservations`
- `POST /api/v1/reservations/{id}/cancel`

## Modelo
Tabela `reservations` (migration `010`).

## Regras
- Lote passa a `reserved` na criação
- Cancelamento liberta o lote se não houver outra reserva activa
- Opcionalmente sincroniza workflow para estado `reservation`

## Interface
- `/reservations` — listagem e cancelamento
- Botão **Criar reserva** no detalhe do negócio

## Auditoria
| Acção | Evento |
|-------|--------|
| Criar | `reservation.create` |
| Cancelar | `reservation.cancel` |

## Testes
`backend/tests/test_reservation_service.py`
