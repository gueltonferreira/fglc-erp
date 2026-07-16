# FEATURE-001 — Venda Completa de Lote

| Campo | Valor |
|-------|-------|
| **ID** | FEATURE-001 |
| **Nome** | Venda Completa de Lote |
| **Versão do documento** | 2.0 |
| **Estado** | Proposta — aguarda aprovação |
| **Autor** | Equipa FGLC ERP |
| **Data** | Julho 2026 |
| **Empreendimento piloto** | Vila Cumbula |
| **Referências** | `docs/BUSINESS_RULES.md`, `docs/WORKFLOWS.md`, `docs/PRD.md` |

---

## Objetivo

Completar o ciclo operacional de **venda de lote** no FGLC ERP, integrando o Workflow Engine (`sale_lot`) com **contratos**, **pagamentos** e **recibos**, de forma a permitir que a equipa comercial conduza uma venda de ponta a ponta — desde a qualificação comercial até à conclusão — com validação automática de regras de negócio, rastreabilidade e interface dedicada.

### Resultado esperado

Ao final desta feature, um utilizador autorizado deve conseguir:

1. Visualizar todas as vendas activas e concluídas num módulo dedicado.
2. Criar contrato (à vista ou parcelado) a partir de uma venda em curso.
3. Registar pagamentos com emissão automática de recibo.
4. Avançar o workflow apenas quando os pré-requisitos financeiros e comerciais estiverem cumpridos.
5. Cancelar uma venda com impacto coerente em lote, contrato e prestações.

### Fora de âmbito

| Item | Motivo | Feature futura |
|------|--------|----------------|
| Tabela `reservations` dedicada | Reserva modelada via workflow | FEATURE-002 |
| Alertas de reserva (15 dias) | Depende de reservas formais | FEATURE-002 |
| Multas por atraso (RN-PAG-03) | Módulo financeiro avançado | Fase 3 |
| Upload/gestão de documentos | Módulo Documentos | Fase 4 |
| Caixa (abertura/fecho) | Módulo Caixa | Fase 3 |
| Portal do cliente | Módulo autónomo | Fase 6 |
| Processo DUAT autónomo | Workflow separado | FEATURE-005 |
| Histórico de preços de lote | RN-LOT-03 parcial | FEATURE futura |
| Estorno de pagamentos (RN-PAG-06) | Requer aprovação gerencial | Fase 3 |

---

## Visão Geral

### Contexto actual

O FGLC ERP já possui:

- **Workflow Engine** genérico com processo `sale_lot` (12 estados).
- **CRM** com leads, pipeline Kanban e conversão lead → cliente.
- **Modelos ORM** de `contracts`, `payments` e `receipts` (migration 002).
- **UI parcial** via `WorkflowPanel` no detalhe do lead.

O que **não existe** de forma integrada:

- API de contratos e pagamentos ligada ao workflow.
- Validação financeira automática nas transições de estado.
- Interface dedicada para conduzir a venda completa.
- Emissão automática de recibos no fluxo operacional.

### Proposta desta feature

```text
┌─────────────────────────────────────────────────────────────────┐
│                     Módulo Vendas (/sales)                     │
│  Lista ──► Detalhe ──► Contrato ──► Pagamentos ──► Workflow    │
└────────────────────────────┬────────────────────────────────────┘
                             │
         ┌───────────────────┼───────────────────┐
         ▼                   ▼                   ▼
   Workflow Engine      Contratos           Pagamentos/Recibos
   (sale_lot)           (CT-{ano}-{seq})    (PG/RC-{ano}-{seq})
         │                   │                   │
         └───────────────────┴───────────────────┘
                             │
                    CRM · Lotes · Clientes
```

### Actores

| Actor | Perfil RBAC | Papel na feature |
|-------|-------------|------------------|
| Comercial | `comercial` | Conduz venda, cria contrato, regista pagamentos, transiciona workflow |
| Gerente | `gerente` | Supervisão, cancelamento, transições financeiras |
| Caixa | `caixa` | Registo de pagamentos |
| Administrador | `administrador` | Acesso total |

### Baseline técnico

| Componente | Estado actual |
|------------|---------------|
| Workflow `sale_lot` | Implementado |
| Guards comerciais (lote, cliente, cancelamento) | Implementado |
| API `/workflow/sales` | Implementado |
| Módulo `app/modules/sales/` | Não aprovado / em alinhamento |
| Migration 009 (ligação contrato ↔ workflow) | Proposta neste documento |

---

## Regras de Negócio

Regras aplicáveis a esta feature, com referência ao documento oficial (`docs/BUSINESS_RULES.md`).

### Comercial e workflow

| ID | Regra | Descrição |
|----|-------|-----------|
| WF-001 | Fluxo linear | Apenas avanço sequencial no fluxo principal; sem regressões |
| WF-002 | Cancelamento documentado | Transição para `cancelled` exige observações obrigatórias |
| WF-003 | Lote antes de Reserva | Lote deve estar associado à venda antes de `reservation` |
| WF-004 | Cliente antes de Reserva | Lead convertido em cliente (automático se necessário) |
| WF-005 | Disponibilidade do lote | Lote `available` ou `reserved` sem conflito com outro fluxo activo |
| WF-006 | Sincronização CRM | Alterações de estado sincronizam lead e lote |

### Contrato

| ID | Regra | Descrição |
|----|-------|-----------|
| RN-CON-01 | Modalidades | `cash` (à vista) ou `installment` (entrada + prestações) |
| RN-CON-02 | Pré-requisitos | Lote reservado/disponível, cliente activo, preço fixado na criação |
| RN-CON-04 | Parcelamento | Entrada > 0; 1 a 6 prestações mensais |
| RN-CON-05 | Arredondamento | Última prestação absorve diferenças de arredondamento |
| RN-CON-06 | Numeração | `CT-{ano}-{sequencial}` único |
| RN-CON-08 | Imutabilidade | Valores contratuais imutáveis após assinatura |
| WF-007 | Contrato antes de entrada | Contrato deve existir antes de `entrada_recebida` |

### Pagamentos e recibos

| ID | Regra | Descrição |
|----|-------|-----------|
| RN-PAG-01 | Associação | Pagamento sempre ligado a contrato |
| RN-PAG-02 | Valor positivo | `amount_paid > 0` e ≥ `amount_due` da prestação |
| RN-PAG-04 | Recibo obrigatório | Cada pagamento gera recibo `RC-{ano}-{seq}` |
| RN-PAG-05 | Quitação | Contrato quitado quando soma pagamentos ≥ total |
| WF-008 | Entrada paga | Entrada registada antes de `entrada_recebida` |
| WF-009 | Quitação antes de Quitado | Contrato integralmente pago antes de `paid_off` |

### Lote

| ID | Regra | Descrição |
|----|-------|-----------|
| RN-LOT-05 | Transições | Sync automático workflow → estado do lote |
| RN-LOT-07 | Vendido após quitação | Lote `sold` apenas em `paid_off` |

### Regras explicitamente adiadas

| ID | Regra | Motivo |
|----|-------|--------|
| RN-PAG-03 | Multas por atraso | Fora de âmbito desta feature |
| RN-PAG-06 | Estorno | Requer fluxo de aprovação gerencial |
| RN-CON-07 | Cancelamento por Gerente | Nesta feature, cancelamento via workflow com permissão `workflow.sales.cancel` |
| RN-RES-04 | Alertas 15 dias | Sem tabela `reservations` |

---

## Fluxo Principal

### Diagrama integrado (comercial + financeiro + workflow)

```text
[Criar Lead]
     │
     ▼
[Workflow inicia em Lead]                    ← automático (CRM)
     │
     ▼
Qualificado → Visita Agendada → Reserva
                                     │
                    [Associar Lote]  │  ← PATCH /workflow/sales/{id}/link
                    [Converter Cliente]│  ← automático (guard)
                                     │
                                     ▼
                          [Criar Contrato]     ← POST /sales/{id}/contract
                                     │
                                     ▼
                          [Registar Entrada]   ← POST .../payments/{id}/pay
                                     │
                                     ▼
                          Entrada Recebida     ← POST /workflow/sales/{id}/transition
                                     │
                                     ▼
                          Contrato Assinado    ← transição + effect (signed_at)
                                     │
                                     ▼
                          Em Pagamento
                                     │
                          [Registar Prestações]
                                     │
                                     ▼
                          Quitado                ← guard: quitação total
                                     │
                                     ▼
                          Lote Entregue → DUAT Emitido → Concluído
```

### Sequência por modalidade

#### À vista (`cash`)

```text
Reserva → Contrato (total = preço lote) → Pagamento integral
       → Entrada Recebida → Contrato Assinado → Em Pagamento → Quitado → … → Concluído
```

#### Parcelado (`installment`)

```text
Reserva → Contrato (entrada + N prestações) → Pagamento entrada
       → Entrada Recebida → Contrato Assinado → Em Pagamento
       → [Pagamento prestação 1..N] → Quitado → … → Concluído
```

### Sincronização de entidades

| Transição workflow | Acção em lote | Acção em lead | Acção em contrato |
|-------------------|---------------|---------------|-------------------|
| `reservation` | `reserved` | `reservation` | — |
| `entrada_recebida` | `in_payment` | `negotiation` | — |
| `contract_signed` | `in_payment` | `negotiation` | `signed` |
| `in_payment` | `in_payment` | `negotiation` | `active` |
| `paid_off` | `sold` | `negotiation` | `paid_off` |
| `completed` | — | `converted` | — |
| `cancelled` | `available`* | `lost` | `cancelled` |

\* Se estava em `reservation`, `entrada_recebida`, `contract_signed` ou `in_payment`.

---

## Fluxos Alternativos

### FA-01 — Lead sem workflow activo

**Condição:** Lead criado antes da integração automática ou workflow terminal.

**Fluxo:**
1. Utilizador abre detalhe do lead.
2. Clica "Iniciar fluxo de venda" (`POST /workflow/sales`).
3. Continua fluxo principal.

**Permissão:** `workflow.sales.create`

---

### FA-02 — Venda à vista (caminho rápido)

**Condição:** Modalidade `cash`, um único pagamento.

**Fluxo:**
1. Criar contrato com `sale_modality=cash`.
2. Registar pagamento integral.
3. Avançar sequencialmente pelos estados financeiros até `paid_off`.

**Nota:** Todos os estados intermédios do workflow são mantidos para auditoria; não há salto de estados.

---

### FA-03 — Associação tardia de lote

**Condição:** Workflow em `lead`/`qualified`/`visit_scheduled` sem lote.

**Fluxo:**
1. Associar lote via painel de workflow.
2. Avançar até `reservation`.
3. Criar contrato.

**Bloqueio:** Não é possível avançar para `reservation` sem lote associado.

---

### FA-04 — Pagamento registado pelo Caixa

**Condição:** Perfil `caixa` com `payments.create`.

**Fluxo:**
1. Caixa acede `/sales/{id}`.
2. Regista pagamento de prestação pendente.
3. Comercial avança workflow após confirmação.

---

### FA-05 — Sincronização via Pipeline CRM

**Condição:** Utilizador move lead no Kanban.

**Fluxo:**
1. `LeadService.update_status` invoca `SaleWorkflowService.sync_from_lead_status`.
2. Se houver mapeamento lead → workflow, transição automática.
3. Se transição violar guards financeiros, erro HTTP 422.

**Limitação:** Mapeamento parcial — estados financeiros do workflow não têm equivalente directo no CRM.

---

## Casos de Erro

### Erros de validação (HTTP 422)

| Código interno | Situação | Mensagem ao utilizador |
|----------------|----------|------------------------|
| `INVALID_TRANSITION` | Salto ou regressão no workflow | `Transição não permitida: {origem} → {destino}` |
| `RULE_VIOLATION` | Guard de negócio | Mensagem específica do guard |
| `CONTRACT_EXISTS` | Segundo contrato na mesma venda | `Já existe contrato para esta venda` |
| `DOWN_PAYMENT_REQUIRED` | Entrada zero em parcelado | `Entrada deve ser maior que zero` |
| `INSTALLMENT_RANGE` | Prestações fora de 1–6 | `Número de prestações deve ser entre 1 e 6` |
| `DOWN_PAYMENT_UNPAID` | Avanço sem entrada paga | `Registe o pagamento da entrada antes de avançar` |
| `NOT_FULLY_PAID` | Avanço para `paid_off` sem quitação | `O contrato não está integralmente quitado` |
| `PAYMENT_ALREADY_PAID` | Pagamento duplicado | `Prestação já está paga` |
| `PAYMENT_AMOUNT_LOW` | Valor inferior ao devido | `Valor pago inferior ao valor em dívida da prestação` |
| `CANCEL_OBSERVATIONS` | Cancelamento sem motivo | `Observações obrigatórias para cancelar o processo` |

### Erros de autorização (HTTP 403)

| Situação | Permissão em falta |
|----------|-------------------|
| Transição financeira | `workflow.sales.transition.financial` |
| Cancelamento de venda | `workflow.sales.cancel` |
| Criação de contrato | `contracts.create` |
| Registo de pagamento | `payments.create` |

### Erros de recurso (HTTP 404)

| Situação | Mensagem |
|----------|----------|
| Venda não encontrada | `Venda não encontrada` |
| Contrato não encontrado | `Contrato não encontrado` |
| Lead/lote/cliente inexistente | Mensagem específica da entidade |

### Erros de conflito (HTTP 409)

| Situação | Mensagem |
|----------|----------|
| Fluxo activo duplicado | `Já existe um fluxo activo` |
| Lote em outro fluxo | `O lote já está reservado noutro fluxo activo` |

---

## Casos de Cancelamento

### CC-01 — Cancelamento comercial (workflow)

**Quem:** Utilizador com `workflow.sales.cancel`

**Quando:** Qualquer estado não terminal (`lead` até `duat_issued`)

**Pré-condição:** Observações obrigatórias (mín. texto não vazio)

**Efeitos:**

| Entidade | Acção |
|----------|-------|
| Workflow | `current_state = cancelled`, `cancelled_at`, `cancelled_reason` |
| Lote | `available` (se estava reservado/em pagamento) |
| Lead | `status = lost`, `lost_reason` |
| Contrato | `status = cancelled`, `cancelled_at` |
| Pagamentos pendentes | `status = cancelled` |
| Pagamentos já pagos | Mantidos (sem estorno nesta feature) |
| Recibos emitidos | Mantidos |

---

### CC-02 — Cancelamento antes de contrato

**Quando:** Estados `lead` até `reservation` sem contrato criado

**Efeitos:** Apenas workflow, lead e lote (se reservado).

---

### CC-03 — Cancelamento após pagamentos parciais

**Quando:** Contrato com entrada ou prestações pagas

**Efeitos:** Mesmos de CC-01. Pagamentos já registados **não são estornados** automaticamente.

**Risco:** Requer processo manual de reembolso (fora de âmbito).

**Mitigação futura:** FEATURE de estorno com aprovação gerencial (RN-PAG-06).

---

### CC-04 — Cancelamento via Pipeline (lead perdido)

**Quando:** Lead movido para `lost` no Kanban

**Efeitos:** Workflow sincroniza para `cancelled` se mapeamento existir.

---

## Estados do Workflow

### Máquina de estados `sale_lot`

| # | Código | Label | Terminal | Financeiro | Permissão extra |
|---|--------|-------|:--------:|:----------:|----------------|
| 1 | `lead` | Lead | | | — |
| 2 | `qualified` | Qualificado | | | — |
| 3 | `visit_scheduled` | Visita Agendada | | | — |
| 4 | `reservation` | Reserva | | | — |
| 5 | `entrada_recebida` | Entrada Recebida | | ✓ | `workflow.sales.transition.financial` |
| 6 | `contract_signed` | Contrato Assinado | | ✓ | `workflow.sales.transition.financial` |
| 7 | `in_payment` | Em Pagamento | | ✓ | `workflow.sales.transition.financial` |
| 8 | `paid_off` | Quitado | | ✓ | `workflow.sales.transition.financial` |
| 9 | `lot_delivered` | Lote Entregue | | | — |
| 10 | `duat_issued` | DUAT Emitido | | | — |
| 11 | `completed` | Concluído | ✓ | | — |
| — | `cancelled` | Cancelado | ✓ | | `workflow.sales.cancel` |

### Grafo de transições

```text
lead → qualified → visit_scheduled → reservation → entrada_recebida
  → contract_signed → in_payment → paid_off → lot_delivered
  → duat_issued → completed

Qualquer não-terminal → cancelled
```

### Guards por transição (proposta)

| Transição para | Guards aplicados |
|----------------|------------------|
| `reservation` | `SaleLotRequireLotGuard`, `SaleLotClientGuard`, `SaleLotLotAvailabilityGuard` |
| `entrada_recebida` | `SaleLotContractGuard`, `SaleLotDownPaymentGuard` |
| `contract_signed` | `SaleLotContractSignedGuard` |
| `paid_off` | `SaleLotPaidOffGuard` |
| `cancelled` | `SaleLotCancelGuard` |

### Estados do contrato

| Estado | Significado |
|--------|-------------|
| `draft` | Criado, aguarda formalização |
| `signed` | Assinado (`contract_signed` no workflow) |
| `active` | Em pagamento de prestações |
| `paid_off` | Integralmente quitado |
| `cancelled` | Cancelado com a venda |

### Estados do lote (sync)

| Workflow | Lote |
|----------|------|
| `reservation` | `reserved` |
| `entrada_recebida` … `in_payment` | `in_payment` |
| `paid_off` | `sold` |
| `cancelled` (de reserva/pagamento) | `available` |

---

## Regras Financeiras

### Criação de contrato

| Campo | Regra |
|-------|-------|
| `total_amount` | Preço do lote no momento da criação (`lots.price`) |
| `down_payment` | `= total_amount` se `cash`; `> 0` e `< total` se `installment` |
| `installment_count` | 1 se `cash`; 1–6 se `installment` |
| `contract_date` | Data da criação (default: hoje) |

### Plano de pagamentos

```text
Modalidade cash:
  └── 1 pagamento: valor = total_amount, vencimento = contract_date

Modalidade installment:
  ├── Pagamento 0 (entrada): valor = down_payment, vencimento = contract_date
  └── Pagamentos 1..N: saldo / N prestações mensais
      └── Última prestação absorve arredondamento
```

**Fórmula:**

```text
saldo = total_amount - down_payment
valor_prestacao = saldo / installment_count
ultima_prestacao = saldo - (valor_prestacao × (installment_count - 1))
```

### Registo de pagamento

| Campo | Regra |
|-------|-------|
| `amount_paid` | > 0 e ≥ `amount_due` |
| `payment_method` | Opcional (texto livre) |
| `bank_reference` | Opcional |
| Recibo | Criado automaticamente com `amount = amount_paid` |

### Quitação

```text
is_fully_paid = ALL pagamentos.status = 'paid'
             AND SUM(amount_paid) >= total_amount
```

### Numeração

| Entidade | Formato | Exemplo |
|----------|---------|---------|
| Contrato | `CT-{ano}-{seq:04d}` | CT-2026-0042 |
| Pagamento | `PG-{ano}-{seq:04d}` | PG-2026-0087 |
| Recibo | `RC-{ano}-{seq:04d}` | RC-2026-0103 |
| Workflow | `WF-{ano}-{seq:04d}` | WF-2026-0015 |

---

## Estrutura das APIs

### Novo módulo: `/api/v1/sales`

| Método | Endpoint | Permissão | Request | Response |
|--------|----------|-----------|---------|----------|
| `GET` | `/sales` | `workflow.sales.view` | `skip`, `limit`, `state`, `search` | `SaleListResponse` |
| `GET` | `/sales/{workflow_id}` | `workflow.sales.view` | — | `SaleDetailResponse` |
| `POST` | `/sales/{workflow_id}/contract` | `contracts.create` | `ContractCreate` | `ContractResponse` |
| `GET` | `/sales/{workflow_id}/contract` | `contracts.view` | — | `ContractResponse` |
| `GET` | `/sales/contracts/{id}/payments` | `payments.view` | — | `PaymentResponse[]` |
| `GET` | `/sales/contracts/{id}/summary` | `contracts.view` | — | `ContractSummaryResponse` |
| `POST` | `/sales/contracts/{id}/payments/{pid}/pay` | `payments.create` | `PaymentRegister` | `PaymentRegisterResponse` |

### APIs existentes reutilizadas: `/api/v1/workflow/sales`

| Método | Endpoint | Função na feature |
|--------|----------|-------------------|
| `POST` | `/workflow/sales` | Iniciar venda por lead |
| `GET` | `/workflow/sales/by-lead/{lead_id}` | Obter venda do lead |
| `GET` | `/workflow/sales/{id}` | Detalhe do workflow |
| `PATCH` | `/workflow/sales/{id}/link` | Associar lote/cliente |
| `GET` | `/workflow/sales/{id}/transitions/allowed` | Próximos estados |
| `POST` | `/workflow/sales/{id}/transition` | Executar transição |

### Schemas principais

```typescript
// ContractCreate
{
  sale_modality: 'cash' | 'installment'
  down_payment: number       // 0 se cash (backend usa preço total)
  installment_count: number  // 1–6
  contract_date?: string     // ISO date
  notes?: string
}

// PaymentRegister
{
  amount_paid: number
  payment_method?: string
  bank_reference?: string
  notes?: string
}

// SaleDetailResponse
{
  workflow: WorkflowInstance
  contract: Contract | null
  summary: ContractSummary | null
}
```

---

## Estrutura do Banco de Dados

### Migration proposta: 009

| Tabela | Coluna | Tipo | Constraints | Descrição |
|--------|--------|------|-------------|-----------|
| `contracts` | `workflow_instance_id` | UUID | FK → `workflow_instances`, UNIQUE | Liga contrato à venda |
| `contracts` | `sale_modality` | VARCHAR(30) | NOT NULL, default `installment` | `cash` ou `installment` |
| `workflow_instances` | `contract_id` | UUID | FK → `contracts`, NULL | Referência denormalizada |

### Tabelas existentes utilizadas

| Tabela | Papel |
|--------|-------|
| `workflow_instances` | Instância da venda (`sale_lot`) |
| `workflow_transitions` | Histórico imutável de estados |
| `workflow_transition_documents` | Documentos por transição |
| `workflow_event_log` | Eventos de domínio (outbox) |
| `contracts` | Contrato de venda |
| `payments` | Plano e registo de pagamentos |
| `receipts` | Recibo por pagamento |
| `lots` | Lote vendido |
| `clients` | Comprador |
| `leads` | Origem comercial |
| `audit_logs` | Auditoria de transições |

### Diagrama relacional

```text
                    ┌──────────────┐
                    │    leads     │
                    └──────┬───────┘
                           │ 1
                           ▼ N
              ┌────────────────────────┐
              │   workflow_instances   │◄────┐
              │   (sale_lot)           │     │
              └──────┬─────────┬───────┘     │
                     │         │             │
              lot_id │         │ contract_id │
                     ▼         ▼             │
              ┌──────────┐  ┌──────────┐      │
              │   lots   │  │ contracts│──────┘
              └──────────┘  └────┬─────┘
                                 │ 1
                                 ▼ N
                            ┌──────────┐
                            │ payments │
                            └────┬─────┘
                                 │ 1
                                 ▼ N
                            ┌──────────┐
                            │ receipts │
                            └──────────┘
```

### Índices relevantes

| Índice | Tabela | Colunas |
|--------|--------|---------|
| `ix_contracts_workflow_instance_id` | `contracts` | `workflow_instance_id` (UNIQUE) |
| `ix_workflow_instances_contract_id` | `workflow_instances` | `contract_id` |
| `uq_workflow_instances_active_subject` | `workflow_instances` | `(workflow_type, subject_type, subject_id)` activo |

---

## Componentes React

### Páginas

| Componente | Rota | Permissão | Função |
|------------|------|-----------|--------|
| `SalesPage` | `/sales` | `workflow.sales.view` | Lista paginada de vendas |
| `SaleDetailPage` | `/sales/:id` | `workflow.sales.view` | Detalhe integrado da venda |

### Componentes de domínio

| Componente | Ficheiro | Função |
|------------|----------|--------|
| `SaleProgressStepper` | `components/sales/SaleProgressStepper.tsx` | Visualização dos 11 estados |
| `SaleContractForm` | `components/sales/SaleContractForm.tsx` | Formulário criação de contrato |
| `SaleContractCard` | `components/sales/SaleContractCard.tsx` | Resumo do contrato activo |
| `SalePaymentList` | `components/sales/SalePaymentList.tsx` | Tabela de prestações |
| `SalePaymentDialog` | `components/sales/SalePaymentDialog.tsx` | Modal de registo de pagamento |
| `SaleFinancialSummary` | `components/sales/SaleFinancialSummary.tsx` | Totais pagos/em dívida |
| `WorkflowPanel` | `components/workflow/WorkflowPanel.tsx` | Transições (reutilizado) |
| `WorkflowTimeline` | `components/workflow/WorkflowTimeline.tsx` | Histórico (reutilizado) |

### Serviços e tipos

| Ficheiro | Conteúdo |
|----------|----------|
| `services/sales.ts` | Cliente HTTP do módulo vendas |
| `services/workflow.ts` | Cliente HTTP workflow (existente) |
| `types/sales.ts` | Tipos TypeScript |
| `lib/sale-utils.ts` | Formatação, labels, elegibilidade |

### Navegação

- Item **"Vendas"** no grupo Comercial (`/sales`)
- Ícone: `ShoppingCart`
- Keywords: venda, contrato, workflow

### Wireframe lógico — `SaleDetailPage`

```text
┌─────────────────────────────────────────────────────────┐
│ ← Voltar    WF-2026-0015              [Badge: Estado]  │
├─────────────────────────────────────────────────────────┤
│ [Stepper: Lead → … → Concluído]                        │
├──────────────────────────┬──────────────────────────────┤
│ Contrato / Formulário    │ WorkflowPanel                │
│ Resumo financeiro        │ (transições + histórico)     │
│ Lista de prestações      │                              │
└──────────────────────────┴──────────────────────────────┘
```

---

## Critérios de Aceitação

| ID | Critério | Prioridade |
|----|----------|:----------:|
| AC-01 | Utilizador com `workflow.sales.view` vê lista de vendas em `/sales` com referência, cliente, lote, estado e progresso financeiro | Must |
| AC-02 | Detalhe em `/sales/:id` mostra workflow, contrato e pagamentos no mesmo ecrã | Must |
| AC-03 | Contrato criado em modalidade `cash` ou `installment` com validação de entrada e prestações | Must |
| AC-04 | Plano de pagamentos gerado automaticamente ao criar contrato | Must |
| AC-05 | Registo de pagamento gera recibo com numeração `RC-{ano}-{seq}` | Must |
| AC-06 | Transição para `entrada_recebida` bloqueada sem entrada paga | Must |
| AC-07 | Transição para `paid_off` bloqueada sem quitação total | Must |
| AC-08 | Cancelamento cancela contrato e prestações pendentes; liberta lote | Must |
| AC-09 | Estado do lote sincroniza com workflow em cada transição | Must |
| AC-10 | Todas as operações respeitam RBAC | Must |
| AC-11 | Testes automatizados cobrem serviços financeiros e guards | Should |
| AC-12 | Resumo financeiro mostra total, pago, saldo e contagem de prestações | Should |
| AC-13 | Item "Vendas" visível no menu para perfis autorizados | Should |

---

## Casos de Teste

### Backend — unitários (pytest)

| ID | Caso | Entrada | Resultado esperado |
|----|------|---------|-------------------|
| TU-01 | Plano parcelado 4x | total=1M, entrada=200K, N=4 | 5 pagamentos; soma = 1M |
| TU-02 | Plano à vista | total=500K, cash | 1 pagamento = 500K |
| TU-03 | Arredondamento | total=1000001, entrada=1, N=3 | Última prestação absorve resto |
| TU-04 | `is_fully_paid` positivo | Todos pagos | `True` |
| TU-05 | `is_fully_paid` negativo | 1 pendente | `False` |
| TU-06 | Entrada paga | installment_number=0 paid | `is_down_payment_paid=True` |
| TU-07 | Transição inválida | reservation → paid_off | `InvalidTransitionError` |
| TU-08 | Cancelamento permitido | reservation → cancelled | Sem excepção |

### Backend — integração (pytest + TestClient)

| ID | Caso | Resultado esperado |
|----|------|-------------------|
| TI-01 | `GET /sales` autenticado | 200, lista paginada |
| TI-02 | `POST /sales/{id}/contract` sem lote | 422 |
| TI-03 | `POST .../pay` gera recibo | 200, `receipt_number` presente |
| TI-04 | Transição `paid_off` sem quitação | 422 |
| TI-05 | Segundo contrato na mesma venda | 422 |

### Frontend — unitários (Vitest)

| ID | Caso | Resultado esperado |
|----|------|-------------------|
| TF-01 | `getSaleStepIndex('reservation')` | 3 |
| TF-02 | `canCreateContract('reservation')` | `true` |
| TF-03 | `canCreateContract('lead')` | `false` |
| TF-04 | `formatMoney(1000000)` | Formato `1 000 000 Mt` (pt-MZ) |

### Testes manuais (UAT)

| ID | Cenário | Passos | Resultado |
|----|---------|--------|-----------|
| UAT-01 | Venda parcelada completa | Lead → Reserva → Contrato → Entrada → … → Concluído | Venda `completed`, lote `sold` |
| UAT-02 | Venda à vista | Contrato cash → pagamento → avançar até Quitado | Quitação em 1 pagamento |
| UAT-03 | Cancelamento em Reserva | Cancelar com motivo | Lote `available`, lead `lost` |
| UAT-04 | Permissão negada | Comercial sem `payments.create` tenta pagar | Botão oculto / 403 |
| UAT-05 | Pipeline CRM | Mover lead para Perdido | Workflow `cancelled` |

---

## Métricas

### Métricas operacionais (pós-implementação)

| Métrica | Descrição | Fonte |
|---------|-----------|-------|
| `sales.active_count` | Vendas não terminais | `workflow_instances` |
| `sales.completed_count` | Vendas concluídas no período | `workflow_instances.completed_at` |
| `sales.cancelled_count` | Vendas canceladas no período | `workflow_instances.cancelled_at` |
| `sales.avg_days_to_complete` | Tempo médio Lead → Concluído | `workflow_transitions` |
| `sales.conversion_rate` | Concluídas / iniciadas | Agregação |
| `contracts.total_value` | Valor total contratado | `contracts.total_amount` |
| `payments.collection_rate` | Pago / contratado | `payments` vs `contracts` |

### Métricas técnicas

| Métrica | Alvo |
|---------|------|
| Tempo de resposta `GET /sales` | < 500 ms (100 registos) |
| Tempo de criação de contrato | < 1 s |
| Cobertura de testes (serviços sales) | ≥ 80% |
| Erros 422 por transição inválida | Monitorizar (indica UX) |

### KPIs de negócio (futuro — dashboard)

- Taxa de conversão Lead → Concluído por empreendimento
- Tempo médio em `reservation` (pressão para FEATURE-002)
- Volume financeiro por modalidade (cash vs installment)

---

## Auditoria

### Eventos auditados

| Evento | `action` | `entity_name` | Quando |
|--------|----------|---------------|--------|
| Transição de workflow | `workflow.transition` | `workflow_instances` | Cada transição |
| Início de workflow | `workflow.created` | `workflow_instances` | Criação |
| Criação de contrato | `contract.created` | `contracts` | Proposta |
| Registo de pagamento | `payment.created` | `payments` | Proposta |
| Emissão de recibo | `receipt.created` | `receipts` | Proposta |
| Cancelamento | `workflow.cancelled` | `workflow_instances` | Cancelamento |

### Dados registados por transição de workflow

| Campo | Tabela |
|-------|--------|
| Utilizador | `workflow_transitions.user_id` |
| Data/hora | `workflow_transitions.transitioned_at` |
| Estados origem/destino | `from_state`, `to_state` |
| Observações | `workflow_transitions.observations` |
| Localização | `latitude`, `longitude`, `location_label` |
| Documentos | `workflow_transition_documents` |
| Evento de domínio | `workflow_event_log` |

### Limitações actuais

- Auditoria de contrato/pagamento **proposta** nesta feature; `audit_logs` em CRUDs legados permanece parcial.
- Sem UI de consulta de auditoria (permissão `audit.view` existe sem ecrã).

---

## Segurança

### Autenticação

- JWT Bearer obrigatório em todos os endpoints.
- Renovação automática via refresh token no frontend.

### Autorização (RBAC)

| Operação | Permissão mínima |
|----------|------------------|
| Listar/ver vendas | `workflow.sales.view` |
| Criar contrato | `contracts.create` |
| Ver contrato | `contracts.view` |
| Registar pagamento | `payments.create` |
| Ver pagamentos | `payments.view` |
| Transicionar workflow | `workflow.sales.transition` |
| Transições financeiras | `workflow.sales.transition.financial` |
| Cancelar venda | `workflow.sales.cancel` |

### Perfil Comercial (proposta)

Deve incluir: `workflow.sales.*`, `contracts.create`, `contracts.view`, `payments.create`, `payments.view`.

### Validações de integridade

- Guards impedem bypass de regras via API directa.
- Um contrato activo por venda (UNIQUE `workflow_instance_id`).
- Um workflow activo por lead (índice parcial).
- Valores monetários como `NUMERIC(14,2)`.
- Contrato imutável após `signed`.

### Dados sensíveis

- Sem exposição de dados de pagamento a utilizadores sem permissão financeira.
- Recibos associados ao pagamento; sem download PDF nesta feature.

---

## Dependências

### Dependências técnicas (existentes)

| Componente | Versão | Papel |
|------------|--------|-------|
| Workflow Engine | migration 008 | Motor de estados |
| CRM | migration 006 | Leads e pipeline |
| Real Estate ORM | migration 002 | Contratos, pagamentos, recibos |
| RBAC | migration 003 | Permissões |
| React Query | 5.x | Cache e mutações |
| FastAPI + SQLAlchemy 2.0 | — | API e persistência |

### Dependências funcionais

```text
FEATURE-001
  ├── Workflow Engine (sale_lot)     ✓ disponível
  ├── CRM (leads, conversão)         ✓ disponível
  ├── CRUD Lotes/Clientes            ✓ disponível
  ├── Modelos contracts/payments     ✓ disponível (ORM)
  └── Migration 009                  ○ proposta
```

### Bloqueadores

| Bloqueador | Impacto | Mitigação |
|------------|---------|-----------|
| Nenhum bloqueador técnico crítico | — | — |

---

## Riscos

| ID | Risco | Probabilidade | Impacto | Mitigação |
|----|-------|:-------------:|:-------:|-----------|
| R-01 | Cancelamento com pagamentos parciais sem estorno | Média | Alto | Documentar processo manual; FEATURE futura RN-PAG-06 |
| R-02 | Sincronização CRM ↔ Workflow divergente | Média | Médio | Guards financeiros bloqueiam transições inválidas via pipeline |
| R-03 | Acoplamento workflow ↔ venda no application service | Alta | Médio | Aceite na Fase 2; refactor planeado pós-feature |
| R-04 | Multas não calculadas (prestações em atraso) | Alta | Baixo | Fora de âmbito; documentar limitação |
| R-05 | Concorrência em transições simultâneas | Baixa | Médio | Campo `version` existe; locking optimista futuro |
| R-06 | Preço do lote alterado após contrato | Baixa | Alto | `total_amount` fixado na criação (RN-CON-02) |
| R-07 | Permissões insuficientes no perfil Comercial | Média | Alto | Validar matriz RBAC na aprovação |

---

## Roadmap da Feature

### Fase 1 — Especificação (actual)

| Entrega | Estado |
|---------|--------|
| Documento FEATURE-001 v2.0 | ✓ Este documento |
| Revisão e aprovação | ○ Aguarda stakeholder |

### Fase 2 — Backend

| Entrega | Estimativa |
|---------|------------|
| Migration 009 | 0.5 dia |
| Módulo `app/modules/sales/` (services, schemas, API) | 2 dias |
| Guards e effects financeiros | 1 dia |
| Testes unitários e integração | 1 dia |

### Fase 3 — Frontend

| Entrega | Estimativa |
|---------|------------|
| Páginas `/sales` e `/sales/:id` | 1.5 dias |
| Componentes de contrato e pagamento | 1.5 dias |
| Navegação e permissões | 0.5 dia |
| Testes Vitest | 0.5 dia |

### Fase 4 — Validação e entrega

| Entrega | Estimativa |
|---------|------------|
| UAT com equipa comercial | 1 dia |
| Actualização ROADMAP, CHANGELOG, relatório | 0.5 dia |
| Deploy migration 009 | 0.5 dia |

**Estimativa total:** 9–10 dias úteis

### Pós-feature (backlog)

| Item | Prioridade |
|------|------------|
| Estorno de pagamentos | Alta |
| Multas por atraso | Média |
| PDF de recibos | Média |
| Auditoria completa em contratos/pagamentos | Média |
| Reservas formais (FEATURE-002) | Alta |

---

## Revisão do Documento

> Secção de auto-revisão técnica. A implementação **não deve iniciar** até aprovação formal.

### Pontos fortes

1. **Âmbito bem delimitado** — integra workflow existente com financeiro base, sem expandir para módulos adjacentes.
2. **Alinhamento com regras oficiais** — referências explícitas a `BUSINESS_RULES.md` com identificação do que fica adiado.
3. **Guards como barreira** — impossível avançar workflow sem cumprir pré-requisitos financeiros.
4. **Reutilização** — aproveita ORM, workflow e componentes UI existentes.
5. **Testabilidade** — casos de teste definidos por camada (unit, integração, UAT).

### Lacunas identificadas

| # | Lacuna | Severidade | Recomendação |
|---|--------|------------|--------------|
| L-01 | Cancelamento com pagamentos parciais não define estorno | Alta | Aceitar como limitação v1; planear RN-PAG-06 |
| L-02 | RN-CON-07 exige Gerente para cancelar contrato; feature usa `workflow.sales.cancel` | Média | Confirmar com negócio qual regra prevalece |
| L-03 | Sincronização CRM parcial pode confundir utilizadores | Média | Desactivar sync automático para estados financeiros no pipeline |
| L-04 | Sem PDF de recibo | Baixa | Aceitar v1; apenas numeração |
| L-05 | Auditoria de contrato/pagamento marcada como proposta | Média | Implementar na Fase 2 backend |

### Questões para aprovação

1. **Cancelamento:** O perfil `comercial` pode cancelar vendas com pagamentos parciais sem estorno automático?
2. **Pipeline CRM:** Deve continuar a sincronizar estados comerciais (lead → qualified → reservation) mas bloquear estados financeiros?
3. **Prestações em atraso:** Aceita-se v1 sem multas (RN-PAG-03 adiada)?
4. **Código existente:** Existe implementação prévia no repositório (`app/modules/sales/`). Deseja-se **validar/alinhar** com esta spec ou **reimplementar** do zero após aprovação?

### Veredicto da revisão

| Critério | Avaliação |
|----------|-----------|
| Completude da especificação | ✓ Adequada |
| Alinhamento com negócio | ✓ Com ressalvas (L-02) |
| Viabilidade técnica | ✓ Alta |
| Risco de scope creep | ✓ Controlado |
| Pronto para implementação | ○ **Aguarda aprovação** |

---

**Próximo passo:** Aprovação do stakeholder. Após aprovação, iniciar Fase 2 (Backend) conforme roadmap acima.

---

*FEATURE-001 — Venda Completa de Lote · FGLC ERP · FGLC Grupo · v2.0*
