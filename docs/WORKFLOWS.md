# Workflows — FGLC ERP

> **Canonical:** [`docs/03_WORKFLOWS.md`](./03_WORKFLOWS.md) — complete workflow diagrams and RC1 paths.

Documentação dos processos de negócio geridos pelo **Workflow Engine**.

---

## 1. Motor de workflow

### Arquitectura

| Camada | Responsabilidade |
|--------|------------------|
| `domain/` | Máquina de estados, value objects, eventos, ports |
| `application/` | `WorkflowApplicationService` — start, transition |
| `infrastructure/` | Persistência, auditoria, event log |
| `definitions/` | Definições de processos registados |
| `integrations/` | Guards e effects por domínio |

### Registo de processos

`WorkflowDefinitionRegistry` (`definitions/registry.py`):

| Código | Nome | Estado |
|--------|------|--------|
| `sale_lot` | Venda de Lote | Implementado |
| `sale` | (alias) | Redirecciona para `sale_lot` |

---

## 2. Processo implementado: Venda de Lote (`sale_lot`)

### 2.1 Fluxo principal

```text
Lead
  ↓
Qualificado
  ↓
Visita Agendada
  ↓
Reserva
  ↓
Entrada Recebida
  ↓
Contrato Assinado
  ↓
Em Pagamento
  ↓
Quitado
  ↓
Lote Entregue
  ↓
DUAT Emitido
  ↓
Concluído
```

### 2.2 Cancelamento

De qualquer estado não terminal, é possível transicionar para **Cancelado** (`cancelled`), com **observações obrigatórias**.

### 2.3 Regras de transição

- Apenas avanço sequencial no fluxo principal (sem regressões como `Quitado → Lead`).
- Transições inválidas retornam HTTP 422.

### 2.4 Guards (pré-transição)

| Guard | Condição |
|-------|----------|
| `SaleLotCancelGuard` | Observações obrigatórias ao cancelar |
| `SaleLotRequireLotGuard` | Lote associado antes de `reservation` |
| `SaleLotClientGuard` | Cliente associado (auto-converte lead se necessário) |
| `SaleLotLotAvailabilityGuard` | Lote disponível; sem conflito com outro fluxo activo |

### 2.5 Effects (pós-transição)

| Effect | Acção |
|--------|-------|
| `SaleLotTerminalTimestampsEffect` | `completed_at` / `cancelled_at` |
| `SaleLotLotSyncEffect` | Actualiza `lots.status` |
| `SaleLotLeadSyncEffect` | Actualiza `leads.status` |

**Mapeamento lote:**

| Estado workflow | Estado lote |
|-----------------|-------------|
| `reservation` | `reserved` |
| `entrada_recebida`, `contract_signed`, `in_payment` | `in_payment` |
| `paid_off` | `sold` |
| `cancelled` (se estava reservado/em pagamento) | `available` |

### 2.6 Estados financeiros e permissões

Estados que exigem `workflow.sales.transition.financial`:

- `entrada_recebida`
- `contract_signed`
- `in_payment`
- `paid_off`

Cancelamento exige `workflow.sales.cancel`.

**Nota:** não há validação de pagamento real; são transições manuais autorizadas.

### 2.7 Dados registados por transição

| Dado | Persistência |
|------|--------------|
| Data | `workflow_transitions.transitioned_at` |
| Utilizador | `workflow_transitions.user_id` |
| Observações | `workflow_transitions.observations` |
| Localização | `latitude`, `longitude`, `location_label` |
| Documentos | `workflow_transition_documents` |
| Auditoria | `audit_logs` (`workflow.transition`) |
| Evento | `workflow_event_log` |

### 2.8 Integração CRM

- **Criar lead** → `SaleWorkflowService.ensure_for_lead()` inicia workflow em `lead`.
- **Alterar estado do lead** (pipeline) → sincroniza com workflow quando há mapeamento.
- **Converter lead** → associa `client_id` ao workflow activo.

Mapeamento parcial lead ↔ workflow em `integrations/sale_lot.py` (`LEAD_STATUS_TO_WORKFLOW`, `WORKFLOW_TO_LEAD_STATUS`).

---

## 3. API

### Genérica

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| GET | `/api/v1/workflow/definitions` | Lista códigos de processos |
| GET | `/api/v1/workflow/definitions/{type}` | Definição e estados |
| POST | `/api/v1/workflow/instances` | Iniciar instância |
| GET | `/api/v1/workflow/instances/{id}` | Detalhe + histórico |
| POST | `/api/v1/workflow/instances/{id}/transition` | Transicionar |

### Venda de lote (facade)

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| POST | `/api/v1/workflow/sales` | Iniciar por `lead_id` |
| GET | `/api/v1/workflow/sales/by-lead/{lead_id}` | Último fluxo do lead |
| GET | `/api/v1/workflow/sales/{id}` | Detalhe |
| PATCH | `/api/v1/workflow/sales/{id}/link` | Associar cliente/lote |
| GET | `/api/v1/workflow/sales/{id}/transitions/allowed` | Próximos estados |
| POST | `/api/v1/workflow/sales/{id}/transition` | Executar transição |

---

## 4. UI

- Componente `WorkflowPanel` no detalhe do lead (`LeadDetailSheet`).
- Badge de estado, selecção de transição, associação de lote, timeline de histórico.
- Permissão `workflow.sales.view` para visualizar; `workflow.sales.create` para iniciar fluxo em leads antigos.

---

## 5. Eventos de domínio

Publicados em `workflow_event_log`:

| Tipo | Quando |
|------|--------|
| `workflow.instance.started` | Início do processo |
| `workflow.state.changed` | Cada transição |
| `workflow.instance.completed` | Estado terminal de sucesso |
| `workflow.instance.cancelled` | Cancelamento |

Handler de notificações: stub em `infrastructure/events/notification_handlers.py` (sem consumo activo).

---

## 4. Integração GIS (Release 0.2)

O módulo GIS (`/map`) visualiza o parcelamento como mapa vectorial SVG — **sem imagens estáticas**.

| Componente | Ligação ao workflow |
|------------|---------------------|
| Cor do lote | `lots.status` via `SaleLotLotSyncEffect` |
| Dossiê digital | `WorkflowInstance` + contratos + pagamentos |
| Pesquisa por cliente | Join `WorkflowInstance.client_id` |
| Reserva no mapa (futuro) | `SaleLotLotAvailabilityGuard` + transição `reservation` |

**Estados no mapa:**

| `lots.status` | Legenda GIS |
|---------------|-------------|
| `available` | Disponível |
| `reserved` | Reservado |
| `in_payment` | Em Pagamento |
| `sold` | Quitado |
| `cancelled` | Cancelado |
| `blocked` | Bloqueado |

API: `GET /api/v1/gis/developments/{id}/map`, `GET /api/v1/gis/lots/{id}/dossier`.

Documentação: `docs/release-0.2/gis.md`, `docs/reports/release-0.2.md`.

---

## Planned

| Processo | Descrição |
|----------|-----------|
| DUAT | Processo autónomo de emissão e tramitação |
| Transferência de titularidade | Novo workflow com múltiplos sujeitos |
| Cancelamento de venda | Processo compensatório com aprovações |
| Arrendamento | Ciclo de contrato de arrendamento |
| Gestão de obras | Marcos, tarefas paralelas, fornecedores |
| Atendimento de clientes | Tickets com SLA e filas |

Melhorias arquitecturais planeadas:

- Definições persistidas em base de dados (versionamento).
- Múltiplos participantes por instância.
- Outbox assíncrono com notificações.
- Sub-workflows e processos paralelos.
- Requisitos documentais obrigatórios por transição.
