# Approval Engine

Motor de aprovações configurável do FGLC ERP. Intercepta operações sensíveis (estornos, cancelamentos, descontos elevados) e encaminha pedidos para aprovadores conforme políticas definidas em base de dados.

## Arquitectura

```
Módulo de negócio (finance, receipts, workflow, …)
        │
        ▼
  ApprovalGateway.submit()     ← ponto único de entrada
        │
        ├── sem política activa → AUTO_EXECUTED (caller executa)
        ├── política + passos   → PENDING (cria approval_request)
        └── force_require sem política → DENIED
        │
        ▼
  ApprovalService              ← inbox, decide, cancel, KPIs
        │
        ├── PolicyEngine         ← matching por operation_code + condições
        ├── AssigneeResolver     ← role / user / department / permission + delegações
        ├── EscalationService    ← SLA e escalação automática
        └── HandlerRegistry      ← execução pós-aprovação (opcional)
```

### Componentes principais

| Componente | Ficheiro | Função |
|------------|----------|--------|
| **Gateway** | `app/modules/approvals/services/gateway.py` | Avalia política e cria pedido ou devolve `AUTO_EXECUTED` |
| **PolicyEngine** | `app/modules/approvals/services/policy_engine.py` | Selecciona política activa de menor `priority` cujas condições JSON são satisfeitas |
| **ApprovalService** | `app/modules/approvals/services/approval_service.py` | Inbox, decisões (approve/reject), avanço sequencial/paralelo, execução |
| **EscalationService** | `app/modules/approvals/services/escalation_service.py` | Processa pedidos/passos em atraso de SLA |
| **HandlerRegistry** | `app/modules/approvals/handler_registry.py` | Registo de handlers que executam a operação após aprovação final |
| **Seed** | `app/modules/approvals/seed.py` | Catálogo de operações e políticas por omissão no arranque da API |

## Códigos de operação (catálogo)

Operações registadas em `OPERATION_CATALOG` (`app/modules/approvals/constants.py`):

| Código | Módulo | Descrição |
|--------|--------|-----------|
| `payment.reverse` | finance | Estorno de pagamento/prestação |
| `payment.register` | finance | Registo de pagamento (política inactiva por omissão) |
| `receipt.cancel` | receipts | Cancelamento de recibo |
| `contract.cancel` | contracts | Cancelamento de contrato |
| `reservation.cancel` | reservations | Cancelamento de reserva |
| `sale.cancel` | workflow | Cancelamento de fluxo de venda |
| `discount.apply` | finance | Desconto comercial (condicional) |
| `reservation.create` | reservations | Criação de reserva (opcional) |
| `lead.convert` | crm | Conversão de lead |
| `contract.create` | contracts | Criação de contrato (opcional) |
| `price.change` | lots | Alteração de preço de lote |
| `refund.create` | finance | Criação de reembolso |
| `owner.change` | sales | Alteração de proprietário/vendedor |

O catálogo é sincronizado no `lifespan` da aplicação via `ensure_approval_catalog()`.

## Políticas por omissão

Criadas automaticamente em `ensure_default_policies()` com código `default_<operation>` (ex.: `default_payment_reverse`):

- **Modo:** `sequential`
- **Passo único:** role `gerente`
- **Prioridade:** 100
- **SLA:** 240 minutos (4 h)
- **auto_execute:** `true` (executa handler após aprovação, se registado)
- **Escalação:** path `default_managerial` (gerente → administrador)

Excepção: `discount.apply` só exige aprovação quando `discount_pct ≥ 10` (`conditions: {"min_discount_pct": 10}`).

Políticas **inactivas** criadas automaticamente (activar manualmente para E2E/produção):

- `default_payment_register` — registo de pagamento (`payment.register`)
- `default_price_change` — alteração de preço de lote (`price.change`)

Para activar: `PATCH /api/v1/approvals/policies/{id}` com `{"is_active": true}`.

### Condições suportadas

| Chave | Comportamento |
|-------|---------------|
| `min_amount` | `context.amount` deve ser ≥ valor |
| `max_amount` | `context.amount` deve ser ≤ valor |
| `min_discount_pct` | `context.discount_pct` deve ser ≥ valor |

Políticas com menor `priority` (número mais baixo) têm precedência.

## Modos de aprovação

- **sequential** — activa o primeiro passo; após aprovação avança para o seguinte.
- **parallel** — activa todos os passos em simultâneo; todos devem ser aprovados.

Grupos `parallel_group` dentro de modo sequencial permitem sub-grupos paralelos.

## Campos de produção (migration 026)

Cada `approval_request` inclui:

| Campo | Descrição |
|-------|-----------|
| `entity` / `action` | Decomposição semântica da operação (ex.: `lot` + `price_change` → `lot.price_change`) |
| `request_metadata` | Metadados opcionais do caller (JSONB) |
| `lock_version` | Controlo de concorrência optimista — incrementado em cada mutação de estado |
| `approval_token` | Token URL-safe para decisão sem sessão (válido 7 dias ou SLA, o que for maior) |
| `token_expires_at` | Expiração do token |
| `token_assignee_id` | Utilizador vinculado ao token (assignee do passo pendente actual) |
| `idempotency_key` | Chave opcional — reutiliza pedido pendente/executado do mesmo requester |

Cada `approval_request_step` inclui `reassignment_count` (incrementado em escalação/reassign manual).

### Optimistic locking

`POST /requests/{id}/decide` e execução manual aceitam `expected_version`. Se `lock_version` divergir → **HTTP 409**.

### Idempotência

`ApprovalGateway.submit(..., idempotency_key=...)` devolve o pedido existente (PENDING ou EXECUTED) em vez de criar duplicado, desde que o requester seja o mesmo.

`execute_approved` é idempotente: pedidos já EXECUTED com sucesso não reexecutam o handler.

### Decisão por token

| Método | Endpoint | Auth | Body |
|--------|----------|------|------|
| POST | `/token/decide` | Nenhuma (token válido) | `{"token": "...", "action": "approve"\|"reject", "comment": "..."}` |

Actua como o `token_assignee_id` vinculado ao passo pendente.

### Reassign manual

| Método | Endpoint | Permissão | Body |
|--------|----------|-----------|------|
| POST | `/requests/{id}/reassign` | `approvals.manage` | `{"resolver_type": "role", "resolver_value": "gerente"}` |

## API REST

Prefixo: `/api/v1/approvals`

### Pedidos e inbox

| Método | Endpoint | Permissão | Descrição |
|--------|----------|-----------|-----------|
| GET | `/inbox` | `approvals.view` | Pedidos pendentes para o utilizador actual |
| GET | `/requests` | `approvals.view` | Listagem global (filtros: status, operation, search) |
| GET | `/requests/{id}` | `approvals.view` | Detalhe de um pedido |
| POST | `/requests/{id}/decide` | `approvals.decide` | `{"action": "approve"\|"reject", "comment": "...", "expected_version": 1}` |
| POST | `/token/decide` | — | Decisão via `approval_token` |
| POST | `/requests/{id}/reassign` | `approvals.manage` | Reassignar passos pendentes |
| POST | `/requests/{id}/cancel` | `approvals.request` | Cancelar pedido pendente (solicitante ou admin) |
| POST | `/requests/{id}/execute` | `approvals.manage` | Reexecutar pedido aprovado após falha de execução |
| GET | `/kpis` | `approvals.view` | Métricas agregadas |

### Integração com operações de negócio

Endpoints sensíveis passam pelo gateway. Quando há política activa:

| Operação | Endpoint | Resposta se PENDING |
|----------|----------|---------------------|
| Estorno | `POST /finance/payments/{id}/reverse` | **HTTP 202** + `request_id` / `reference_number` |
| Cancelar recibo | `POST /finance/receipts/{id}/cancel` | HTTP 202 |
| Cancelar contrato | `POST /contracts/{id}/cancel` | HTTP 202 |
| Cancelar reserva | `POST /reservations/{id}/cancel` | HTTP 202 |
| Cancelar venda | `POST /workflow/sales/{id}/transition` (`to_state=cancelled`) | HTTP 202 |
| Desconto ≥10% | pagamentos / quitação antecipada | HTTP 202 |
| Alterar preço lote | `PATCH /lots/{id}` (campo `price`) | HTTP 202 |
| Registar pagamento | `POST /sales/contracts/{id}/payments/{id}/pay` | HTTP 202 (se política activa) |

Resposta **HTTP 202** inclui: `request_id`, `reference_number`, `approval_token`, `entity`, `action`, `lock_version`.

Sem política activa → execução directa (comportamento legado, `AUTO_EXECUTED`).

### Administração

| Método | Endpoint | Permissão | Descrição |
|--------|----------|-----------|-----------|
| GET/POST | `/operations` | `approvals.manage` | Catálogo de operações |
| GET/POST/PATCH | `/policies` | `approvals.manage` | CRUD de políticas e passos |
| GET/POST | `/escalation-paths` | `approvals.manage` | Paths de escalação |
| GET/POST/DELETE | `/delegations` | `approvals.manage` | Delegações temporárias |
| POST | `/process-sla` | `approvals.manage` | Processar pedidos em atraso de SLA |

### Permissões RBAC

| Código | Perfis típicos |
|--------|----------------|
| `approvals.view` | gerente, comercial, caixa, financeiro, jurídico, administrador |
| `approvals.decide` | gerente, financeiro, administrador |
| `approvals.request` | todos os perfis com acesso a operações sensíveis |
| `approvals.manage` | administrador |

## Integração nos módulos

Antes de executar uma operação sensível, o módulo deve chamar:

```python
from app.modules.approvals.services.gateway import ApprovalGateway
from app.modules.approvals.constants import GatewayStatus, OperationCode

result = await ApprovalGateway.submit(
    db,
    operation_code=OperationCode.PAYMENT_REVERSE,
    # ou explicitamente: entity='payment', action='reverse'
    subject_type='payment',
    subject_id=payment_id,
    payload={'reason': reason, 'partial_amount': str(amount)},
    requested_by=current_user,
    metadata={'source': 'finance_api'},
    amount=amount,
    context={'amount': float(amount)},
    idempotency_key=f'reverse-{payment_id}',  # opcional
)

if result.status == GatewayStatus.PENDING:
    # Devolver 202 ou mensagem ao cliente — aguarda aprovação
    return result
if result.status == GatewayStatus.DENIED:
    raise HTTPException(403, result.message)
# AUTO_EXECUTED → prosseguir com execução normal
```

Para executar após aprovação, registar handler no arranque do módulo:

```python
from app.modules.approvals.handler_registry import HandlerRegistry

async def handle_payment_reverse(db, request, actor_id):
    # request.payload contém os dados submetidos
    ...
    return {'payment_id': str(request.subject_id)}

HandlerRegistry.register('payment.reverse', handle_payment_reverse)
```

## Delegações

Delegações activas (`approval_delegations`) redireccionam assignees: se o gerente delegou para outro utilizador, o pedido aparece na inbox do delegado. O solicitante **não pode** auto-aprovar o próprio pedido (403).

## SLA e escalação

- Cada pedido/passo tem `sla_deadline_at`.
- `POST /approvals/process-sla` (cron ou manual) chama `EscalationService.process_overdue()`.
- Com path configurado, reassigna passos pendentes ao nível seguinte (ex.: gerente → administrador).
- Cada reassign incrementa `reassignment_count` no passo (auditável).

## Configuração

1. **Activar/desactivar política:** `PATCH /api/v1/approvals/policies/{id}` com `{"is_active": false}`.
2. **Nova política:** `POST /api/v1/approvals/policies` com `operation_code`, `mode`, `priority`, `conditions`, `steps[]`.
3. **Nova operação:** `POST /api/v1/approvals/operations` antes de criar política.
4. **Delegação:** `POST /api/v1/approvals/delegations` com `from_user_id`, `to_user_id`, janela temporal.

## Testes

```bash
cd backend
./venv/bin/python -m pytest \
  tests/test_approval_engine.py \
  tests/test_approval_engine_gateway.py \
  tests/test_approval_engine_e2e.py \
  tests/test_approval_engine_production.py -q
```

| Ficheiro | Cobertura |
|----------|-----------|
| `test_approval_engine.py` | Integração HTTP (inbox, sequential/parallel, delegation, reject, RBAC, SLA) |
| `test_approval_engine_gateway.py` | PolicyEngine, Gateway AUTO/PENDING/DENIED, EscalationService |
| `test_approval_engine_e2e.py` | Reserva, cancel, contract, payment, reverse, discount, price, sale cancel, audit, RBAC |
| `test_approval_engine_production.py` | entity/action/metadata, tokens, optimistic lock, idempotency, reassign |

Credenciais: `admin@fglc.com` / `Admin@123`, `gerente@fglc.com` / `Gerente@123`, `comercial@fglc.com` / `Comercial@123`, `caixa@fglc.com` / `Caixa@123`.

## Script manual de validação

1. Login **caixa** → estornar pagamento pago → HTTP 202 com `entity=payment`, `action=reverse`, `approval_token`, `lock_version`.
2. Login **gerente** → inbox → abrir detalhe → confirmar metadata + versão → Aprovar com `expected_version`.
3. Repetir estorno → GET inbox → decidir via `POST /approvals/token/decide` com o token da resposta 202 (sem Bearer).
4. Optimistic lock: decidir com `expected_version: 999` → HTTP 409.
5. Idempotência: dois submits iguais com mesma `idempotency_key` → mesmo `request_id`.
6. Reassign: admin `POST /requests/{id}/reassign` para `administrador` → `reassignment_count` incrementa.
7. Desconto ≥10% no pagamento → PENDING → approve → executa.
8. Activar política `default_price_change` → PATCH lote preço → 202 → approve → preço actualizado.
9. Activar `default_payment_register` → registar pagamento → 202 → approve.
10. Parallel policy (2 roles) → ambos aprovam → executed.
11. Sequential 2 níveis → gerente depois admin.
12. SLA: forçar deadline no passado → `POST /process-sla` → escalated + reassign.
13. Delegação gerente→admin → caixa submete → admin vê inbox e aprova.
14. Cancelar reserva/venda → fluxo 202 → approve.
15. Auditoria: filtrar `approval.*` e confirmar request/approve/execute/escalate.
16. RBAC: comercial sem `approvals.decide` → 403 no decide; com view → vê histórico próprio/inbox conforme permissões.
17. Happy path comercial sem reverse/cancel/desconto elevado continua sem 202.
