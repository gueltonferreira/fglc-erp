# Revisão Crítica do Workflow Engine — FGLC ERP

| Campo | Valor |
|-------|-------|
| Produto | FGLC ERP |
| Componente | Workflow Engine (`backend/app/modules/workflow/`) |
| Data do relatório | Julho 2026 |
| Tipo | Revisão arquitectural (sem implementação) |
| Objectivo | Avaliar capacidade de suportar processos de negócio sem alterações estruturais |

---

## 1. Resumo executivo

O motor de workflow já possui elementos correctos para um **kernel de processos**: máquina de estados declarativa, instância genérica por `subject_type`/`subject_id`, histórico de transições, auditoria, anexos, localização e eventos.

**Porém, ainda não deve ser tratado como componente central do ERP** porque o serviço de aplicação, as queries e algumas políticas permanecem acopladas à venda de lote.

| Indicador | Avaliação |
|-----------|-----------|
| Fundação arquitectural | Promissora |
| Pronto como engine transversal | Não |
| Processos suportados sem mudança estrutural | 1 de 7 (parcialmente) |

**Recomendação:** Consolidar o Workflow Engine como bounded context próprio, com definições versionadas, regras declarativas, participantes múltiplos, outbox real, concorrência controlada e suporte a processos compostos — **antes** de implementar novos processos de negócio.

---

## 2. Arquitectura actual

### 2.1 Camadas

```text
workflow/
├── domain/           # State machine, value objects, events, ports, exceptions
├── application/      # WorkflowApplicationService (start, transition)
├── infrastructure/   # SqlAlchemyWorkflowRepository, audit, event dispatcher
├── definitions/      # Processos registados (sale_lot) + registry
├── integrations/     # Guards e effects por domínio (CRM, Lote)
├── services/         # SaleWorkflowService (facade)
├── schemas/          # DTOs Pydantic
└── api/              # instances (genérico) + sales (facade)
```

### 2.2 Fluxo de transição

```text
1. Validar estado terminal e transição no grafo (WorkflowDefinition)
2. Executar guards (regras de negócio pré-transição)
3. Persistir WorkflowTransition + actualizar instância
4. Executar effects (sync lead/lote)
5. Escrever audit_logs + workflow_event_log
6. Publicar eventos de domínio (síncrono, persistido)
```

### 2.3 Componentes do domínio

| Componente | Ficheiro | Responsabilidade |
|------------|----------|------------------|
| `WorkflowDefinition` | `domain/state_machine.py` | Máquina de estados declarativa |
| `StateDefinition` | `domain/state_machine.py` | Metadados de cada estado |
| `SubjectReference` | `domain/value_objects.py` | Referência polimórfica ao sujeito |
| `TransitionPayload` | `domain/value_objects.py` | Dados da transição (obs, docs, geo) |
| `GeoLocation` | `domain/value_objects.py` | Latitude, longitude, label |
| `WorkflowHooks` | `domain/hooks.py` | Agregação de guards e effects |
| Ports | `domain/ports.py` | Repository, Audit, Events, Guards, Effects |
| Domain Events | `domain/events.py` | Started, Changed, Completed, Cancelled |

### 2.4 Persistência

| Tabela | Função |
|--------|--------|
| `workflow_instances` | Instância activa com `subject_type`/`subject_id`, `version`, `context_json` |
| `workflow_transitions` | Log imutável de cada transição |
| `workflow_transition_documents` | Ligação N:N transição ↔ documento |
| `workflow_event_log` | Outbox de eventos de domínio |

### 2.5 Processo implementado: `sale_lot`

```text
Lead → Qualificado → Visita Agendada → Reserva → Entrada Recebida
  → Contrato Assinado → Em Pagamento → Quitado → Lote Entregue
  → DUAT Emitido → Concluído

(cancelamento possível de qualquer estado não terminal → Cancelado)
```

---

## 3. Capacidade por processo

Avaliação da capacidade de suportar cada processo **sem alterações estruturais** no motor.

| Processo | Capacidade | Observação |
|----------|------------|------------|
| **Venda de Lotes** | Parcialmente suportado | Existe definição `sale_lot`, máquina linear, auditoria, eventos e regras de lote/lead. Ainda há acoplamento forte a CRM/Lote e regras hardcoded. |
| **DUAT** | Não suportado como processo autónomo | Hoje é apenas estado (`duat_issued`) dentro da venda. Falta definição própria para tramitação, documentos, aprovações, prazos e relação com lote/cliente. |
| **Transferência de titularidade** | Não suportado | Pode usar `subject_type`, mas faltam múltiplos sujeitos, aprovações, documentos obrigatórios e efeitos nos aggregates de titularidade. |
| **Cancelamento de venda** | Parcialmente suportado | Existe estado `cancelled` e observações obrigatórias para venda. Falta processo reversível/compensatório próprio com aprovação, impactos financeiros e lote. |
| **Arrendamento** | Não suportado | Exige workflow de contrato, renovação, caução, vistoria, cobrança recorrente e término. O motor precisa regras temporais e eventos agendados. |
| **Gestão de obras** | Não suportado | Exige tarefas paralelas, marcos, dependências, medições, inspeções e fornecedores. A máquina actual é essencialmente linear. |
| **Atendimento de clientes** | Parcialmente suportável | Pode modelar tickets simples, mas faltam SLA, prioridade, filas, responsáveis, reabertura e métricas operacionais. |

**Resultado:** 0 processos totalmente suportados, 3 parcialmente, 4 não suportados.

---

## 4. O que está bem

1. **Separação definição / instância / transição** — o desenho acerta ao separar o que é declarativo (grafo) do que é runtime (instância + histórico).

2. **`WorkflowDefinition` impede regressões** — transições inválidas como `Quitado → Lead` ou `Contrato Assinado → Reserva` são bloqueadas no domínio.

3. **Histórico imutável** — `workflow_transitions` é uma boa base de auditoria operacional com data, utilizador, observações, localização e documentos.

4. **`workflow_event_log`** — cria caminho para notificações e integrações assíncronas (outbox pattern).

5. **Guards e Effects como ports** — permite plugar regras de negócio sem alterar o kernel.

6. **`SubjectReference` polimórfico** — `subject_type` + `subject_id` permite associar qualquer aggregate.

7. **Versionamento de instância** — campo `version` preparado para locking optimista.

8. **API dual** — endpoints genéricos (`/instances`) e facade de domínio (`/sales`) demonstram extensibilidade.

---

## 5. Risco principal

> O maior risco é o motor virar uma camada "genérica por nome", mas com regras, permissões e contextos específicos de venda espalhados no núcleo.

**Evidências de acoplamento:**

| Local | Acoplamento |
|-------|-------------|
| `WorkflowApplicationService._apply_sale_context()` | Preenche `lead_id`, `client_id`, `lot_id` no kernel |
| `WorkflowApplicationService.start_sale_for_lead()` | Método específico de venda no serviço genérico |
| `WorkflowApplicationService.ensure_sale_for_lead()` | Idem |
| `get_allowed_transitions()` | Importa `SALE_LOT_FINANCIAL_STATES` directamente |
| `WorkflowInstance` (ORM) | Colunas denormalizadas `lead_id`, `client_id`, `lot_id` no modelo genérico |
| `integrations/sale_lot.py` | Guards/effects importam `LeadService`, `Lot` directamente |

Isto dificultaria DUAT, titularidade, arrendamento, obras e atendimento porque cada novo processo acabaria exigindo alterações no core.

---

## 6. Limitações estruturais

| # | Limitação | Impacto |
|---|-----------|---------|
| 1 | **Acoplamento ao domínio de venda** | `WorkflowApplicationService` tem `_apply_sale_context`, `start_sale_for_lead` e regras financeiras de `sale_lot` dentro do serviço geral. |
| 2 | **Modelo de sujeito insuficiente** | `subject_type`/`subject_id` cobre um aggregate principal, mas processos como transferência exigem múltiplos participantes e relações tipadas. |
| 3 | **Definições em código** | Cada novo processo requer alteração e deploy. Para componente central, definições devem ser versionadas e persistidas/configuráveis. |
| 4 | **Regras pouco declarativas** | Guards/effects existem, mas não têm metadados, prioridade, severidade, mensagens estruturadas ou requisitos visíveis para UI/API. |
| 5 | **Sem workflows paralelos** | O grafo suporta estados e transições, mas não sub-processos, joins, forks, tarefas paralelas ou dependências entre marcos. |
| 6 | **Eventos ainda não são outbox real** | `published_at` é definido no momento da gravação; falta dispatcher assíncrono, retries, idempotência e consumidores. |
| 7 | **Concorrência frágil** | Há `version`, mas não há lock optimista/pessimista aplicado na transição. Duas transições simultâneas podem competir. |
| 8 | **Documentos sem semântica** | Anexa IDs, mas não valida tipo, obrigatoriedade, validade, assinatura ou quem aprovou o documento. |

---

## 7. Guards e effects actuais (`sale_lot`)

### 7.1 Guards (pré-transição)

| Guard | Condição | Ficheiro |
|-------|----------|----------|
| `SaleLotCancelGuard` | Observações obrigatórias ao cancelar | `integrations/sale_lot.py` |
| `SaleLotRequireLotGuard` | Lote associado antes de `reservation` | `integrations/sale_lot.py` |
| `SaleLotClientGuard` | Cliente associado (auto-converte lead) | `integrations/sale_lot.py` |
| `SaleLotLotAvailabilityGuard` | Lote disponível; sem conflito com outro fluxo | `integrations/sale_lot.py` |

### 7.2 Effects (pós-transição)

| Effect | Acção | Ficheiro |
|--------|-------|----------|
| `SaleLotTerminalTimestampsEffect` | `completed_at` / `cancelled_at` | `integrations/sale_lot.py` |
| `SaleLotLotSyncEffect` | Actualiza `lots.status` | `integrations/sale_lot.py` |
| `SaleLotLeadSyncEffect` | Actualiza `leads.status` | `integrations/sale_lot.py` |

### 7.3 Mapeamento lead ↔ workflow

Mapeamento parcial em `integrations/sale_lot.py`:

- `WORKFLOW_TO_LEAD_STATUS` — estado workflow → estado lead
- `LEAD_STATUS_TO_WORKFLOW` — estado lead → estado workflow

Estados sem mapeamento bidireccional completo podem divergir entre CRM e workflow.

---

## 8. Recomendações prioritárias

| # | Recomendação | Resultado esperado |
|---|--------------|-------------------|
| 1 | **Separar kernel do domínio** — Mover tudo que menciona lead/lote/financeiro para adapters de `sale_lot`; o application service deve conhecer apenas definição, sujeito, transição, guards/effects e eventos. | Kernel genuinamente agnóstico |
| 2 | **Criar `WorkflowDefinitionStore`** — Persistir definições, estados, transições, versões, requisitos documentais, permissões e SLA em tabelas próprias. | Novos processos sem deploy |
| 3 | **Adicionar participantes** — Criar `workflow_subjects` ou `workflow_participants` para múltiplos aggregates: lead, cliente antigo, cliente novo, lote, contrato, obra, fornecedor. | Suporte a titularidade, obras |
| 4 | **Formalizar regras** — Separar `Guard`, `Requirement`, `Effect` e `Policy`; retornar resultados estruturados em vez de apenas exceções. | UI pode mostrar requisitos antes da transição |
| 5 | **Implementar outbox real** — Eventos com `pending/published/failed`, retry, idempotency key e handlers de notificação desacoplados. | Notificações funcionais |
| 6 | **Adicionar locking** — Usar versão optimista na transição e/ou `SELECT FOR UPDATE` no aggregate de workflow e recursos críticos como lote. | Concorrência segura |
| 7 | **Suportar processos compostos** — Adicionar sub-workflows, tarefas, responsáveis, filas, prazos, forks/joins simples e dependências para obras/atendimento. | Obras, atendimento, arrendamento |
| 8 | **Governança operacional** — Criar catálogo de processos, ownership por domínio, convenções de estado, naming, versionamento e métricas. | Escalabilidade organizacional |

---

## 9. Arquitectura alvo

```text
┌─────────────────────────────────────────────────────────────────┐
│                         KERNEL                                   │
│  State machine · Transições · Eventos · Auditoria · Locking     │
│  Persistência genérica · Sem referência a lead/lote/cliente     │
└──────────────────────────┬──────────────────────────────────────┘
                           │
          ┌────────────────┼────────────────┐
          │                │                │
┌─────────▼──────┐ ┌──────▼───────┐ ┌──────▼───────┐
│  Process       │ │  Process     │ │  Process     │
│  Definitions   │ │  Definitions │ │  Definitions │
│  (sale_lot)    │ │  (duat)      │ │  (rental)    │
│  versionadas   │ │  versionadas │ │  versionadas │
└─────────┬──────┘ └──────┬───────┘ └──────┬───────┘
          │                │                │
          └────────────────┼────────────────┘
                           │
          ┌────────────────┼────────────────┐
          │                │                │
┌─────────▼──────┐ ┌──────▼───────┐ ┌──────▼───────┐
│  Adapter: CRM  │ │  Adapter:    │ │  Adapter:    │
│  Guards/Effects│ │  Real Estate │ │  Documents   │
└────────────────┘ └──────────────┘ └──────────────┘
          │                │                │
┌─────────▼──────┐ ┌──────▼───────┐ ┌──────▼───────┐
│  Adapter:      │ │  Adapter:    │ │  Adapter:    │
│  Finance       │ │  Notifications│ │  GIS         │
└────────────────┘ └──────────────┘ └──────────────┘
```

### 9.1 Kernel (núcleo)

- State machine, transições, eventos, auditoria, locking e persistência.
- **Sem referência** a lead, lote, cliente, pagamento ou obra.

### 9.2 Process Definitions

- Definições versionadas de Venda, DUAT, Titularidade, Arrendamento, Obras e Atendimento.
- Estados, transições, permissões, SLAs e documentos obrigatórios.

### 9.3 Adapters

- Guards/effects por bounded context: CRM, Real Estate, Documents, Finance e Notifications.
- Cada adapter integra sem contaminar o kernel.

---

## 10. Eventos de domínio

| Tipo | Quando | Consumidor actual |
|------|--------|-------------------|
| `workflow.instance.started` | Início do processo | Nenhum (outbox) |
| `workflow.state.changed` | Cada transição | Nenhum (outbox) |
| `workflow.instance.completed` | Estado terminal de sucesso | Nenhum (outbox) |
| `workflow.instance.cancelled` | Cancelamento | Nenhum (outbox) |

Handler de notificações: stub em `infrastructure/events/notification_handlers.py`.

---

## 11. Testes existentes

| Ficheiro | Cobertura |
|----------|-----------|
| `tests/test_workflow_state_machine.py` | Estado inicial, transições válidas/inválidas, terminais, cancelamento |
| `tests/test_health.py` | Health check da API |

Os testes documentam o comportamento actual sem alterar regras de negócio.

---

## 12. Conclusão

O Workflow Engine **pode evoluir para o centro operacional do ERP**, mas ainda **não suporta os sete processos avaliados sem alterações estruturais**.

| Processo | Veredicto |
|----------|-----------|
| Venda de Lotes | Funcional com ressalvas de acoplamento |
| DUAT | Requer processo autónomo |
| Transferência de titularidade | Requer participantes múltiplos |
| Cancelamento de venda | Parcial; falta processo compensatório |
| Arrendamento | Requer regras temporais e eventos agendados |
| Gestão de obras | Requer tarefas paralelas e dependências |
| Atendimento de clientes | Possível para tickets simples; falta SLA/filas |

**Decisão recomendada:** Estabilizar o kernel genérico (recomendações 1–6) **antes** de adicionar novas funcionalidades de negócio. A fase actual deve focar em desacoplamento e testes, não em novos processos.

---

*Relatório baseado na revisão arquitectural realizada sobre o código em `backend/app/modules/workflow/` e documentação em `docs/WORKFLOWS.md`.*
