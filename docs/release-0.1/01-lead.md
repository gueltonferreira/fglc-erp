# Feature 01 — Lead (Release 0.1)

## Objetivo
Capturar e gerir prospectos comerciais, sincronizados com o workflow de venda.

## API
- `GET /api/v1/crm/leads` — listagem paginada
- `POST /api/v1/crm/leads` — criar lead (inicia workflow `sale_lot`)
- `PATCH /api/v1/crm/leads/{id}` — actualizar
- `PATCH /api/v1/crm/leads/{id}/status` — mudar estado
- `POST /api/v1/crm/leads/{id}/convert` — converter em cliente
- `DELETE /api/v1/crm/leads/{id}` — soft delete
- `GET /api/v1/crm/leads/pipeline` — vista kanban

## Interface
- `/crm/leads` — lista e formulário
- `/crm/pipeline` — pipeline visual

## Auditoria
| Acção | Evento |
|-------|--------|
| Criar | `lead.create` |
| Actualizar | `lead.update` |
| Converter | `lead.convert` |
| Eliminar | `lead.delete` |

## Testes
`backend/tests/test_release_lead.py`
