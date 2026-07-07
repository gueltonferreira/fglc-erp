# Feature 02 — Cliente (Release 0.1)

## Objetivo
Gerir a carteira de clientes associados a negócios e contratos.

## API
- `GET /api/v1/clients`
- `POST /api/v1/clients`
- `PATCH /api/v1/clients/{id}`
- `DELETE /api/v1/clients/{id}`

## Interface
- `/clients` — CRUD completo

## Auditoria
| Acção | Evento |
|-------|--------|
| Criar | `client.create` |
| Actualizar | `client.update` |
| Eliminar | `client.delete` |

## Testes
`backend/tests/test_release_client.py`
