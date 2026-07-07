# Padrões de API — FGLC ERP

Convenções observadas no código actual do backend FastAPI.

---

## 1. Base URL e versão

| Item | Valor |
|------|-------|
| Prefixo global | `/api/v1` |
| OpenAPI | `/api/docs` |
| ReDoc | `/api/redoc` |
| Health check | `GET /health` (fora do prefixo v1) |

---

## 2. Autenticação

- Esquema: **Bearer JWT** (`Authorization: Bearer <access_token>`).
- Endpoints públicos: `POST /auth/login`, `POST /auth/refresh`.
- Endpoints protegidos: `Depends(require_permission(...))` ou `get_authenticated_user`.

### Resposta de login

```json
{
  "access_token": "...",
  "refresh_token": "...",
  "token_type": "bearer",
  "role": "comercial",
  "permissions": ["dashboard.view", "leads.view", ...]
}
```

---

## 3. Autorização (RBAC)

- Permissões definidas em `PermissionCode` (`backend/app/core/permissions.py`).
- Formato: `<modulo>.<recurso>.<accao>` (ex.: `leads.create`, `workflow.sales.transition`).
- Erro de permissão: **403** com `detail` descritivo.

```python
@router.get('')
async def list_items(
    _auth=Depends(require_permission(PermissionCode.CLIENTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    ...
```

---

## 4. Formato de respostas

### 4.1 Recurso único

Schema Pydantic dedicado (`LeadResponse`, `WorkflowInstanceResponse`, etc.).

### 4.2 Listagem paginada

```json
{
  "items": [...],
  "total": 42,
  "skip": 0,
  "limit": 50
}
```

Modelo: `PaginatedResponse[T]` em `app/schemas/common.py`.

Parâmetros de query:

| Parâmetro | Tipo | Default | Máx. |
|-----------|------|---------|------|
| `skip` | int | 0 | — |
| `limit` | int | 50 | 200 |
| `search` | string | — | 100 chars (onde aplicável) |

### 4.3 Mensagens simples

```json
{ "message": "Lead eliminado" }
```

Modelo: `MessageResponse`.

---

## 5. Métodos HTTP

| Operação | Método | Exemplo |
|----------|--------|---------|
| Listar | GET | `GET /clients` |
| Obter | GET | `GET /clients/{id}` |
| Criar | POST | `POST /clients` → **201** |
| Actualizar parcial | PATCH | `PATCH /clients/{id}` |
| Eliminar (soft) | DELETE | `DELETE /clients/{id}` |
| Acção de domínio | POST | `POST /crm/leads/{id}/convert` |

Não se usa PUT nos endpoints actuais.

---

## 6. Códigos de estado HTTP

| Código | Uso |
|--------|-----|
| 200 | Sucesso (GET, PATCH, POST acção) |
| 201 | Recurso criado |
| 401 | Token ausente, inválido ou expirado |
| 403 | Permissão insuficiente |
| 404 | Recurso não encontrado |
| 409 | Conflito (ex.: workflow activo duplicado, lead convertido) |
| 422 | Validação Pydantic ou regra de negócio (workflow) |

### Erros de workflow

Mapeados em `workflow/api/errors.py`:

- `WorkflowNotFoundError` → 404
- `WorkflowConflictError` → 409
- `InvalidTransitionError`, `WorkflowRuleViolationError`, `WorkflowTerminalError` → 422

---

## 7. Organização de routers

```text
app/api/v1/router.py          # Agrega routers legados + módulos
app/modules/crm/api/router.py
app/modules/workflow/api/router.py
```

Tags OpenAPI por domínio: `CRM — Leads`, `Workflow Engine`, `Workflow — Venda de Lote`.

---

## 8. Validação

- **Request:** schemas Pydantic com `Field(...)` (min/max length, tipos).
- **Response:** `response_model=` no decorator FastAPI.
- **ORM → DTO:** `model_config = ConfigDict(from_attributes=True)` ou serviços de enriquecimento.

---

## 9. Dependências injectadas

| Dependência | Uso |
|-------------|-----|
| `get_db` | Sessão async SQLAlchemy |
| `require_permission(code)` | Auth + verificação RBAC |
| `get_authenticated_user` | Auth com `user` e `permissions` |

---

## 10. Convenções de nomenclatura

| Item | Convenção |
|------|-----------|
| URLs | `kebab-case` implícito via paths (`/follow-ups`, `/workflow/sales`) |
| Recursos | plural (`/clients`, `/developments`) |
| IDs | UUID na path (`/{client_id}`) |
| Campos JSON | `snake_case` |
| Datas | ISO 8601 com timezone (`TIMESTAMPTZ`) |

---

## 11. Frontend (cliente HTTP)

- Cliente Axios em `frontend/src/services/api.ts`.
- Base URL: `VITE_API_URL` ou `http://localhost:8000/api/v1`.
- Interceptor de refresh automático em 401.
- Serviços por domínio: `resources.ts`, `crm.ts`, `workflow.ts`.

---

## Planned

- Versionamento de API (`/api/v2`) quando houver breaking changes.
- Cabeçalhos de correlação (`X-Request-ID`) para tracing.
- Rate limiting e política CORS restrita em produção.
- Formato de erro unificado (RFC 7807 Problem Details).
- Filtros e ordenação padronizados em todas as listagens.
- Documentação OpenAPI gerada por módulo com exemplos de payload.
