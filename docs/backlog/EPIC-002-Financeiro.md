# EPIC-002 — Financeiro

| Campo | Valor |
|-------|-------|
| Produto | FGLC Platform |
| Épico | Financeiro |
| Objetivo do épico | Controlar contratos, pagamentos, recibos, caixa, multas e indicadores financeiros |
| Estado geral | Parcial |
| Prioridade | Alta |

---

## FEATURE-009 — Contratos de Venda

- **Objetivo:** Formalizar contratos de venda com numeração única, modalidade e valor contratual fixado.
- **Prioridade:** Alta
- **Dependências:** FEATURE-001, Clientes, Lotes, Workflow.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Parcial
- **Critérios de Aceitação:**
  - Contrato possui número único `CT-{ano}-{sequencial}`.
  - Contrato fixa valor do lote no momento da venda.
  - Contrato suporta modalidade à vista e parcelada.
  - Contrato assinado não permite alteração de valores.
  - Contrato está associado a cliente, lote, vendedor e workflow.

---

## FEATURE-010 — Plano de Pagamentos

- **Objetivo:** Gerar automaticamente prestações de contrato, incluindo entrada inicial e parcelas mensais.
- **Prioridade:** Alta
- **Dependências:** FEATURE-009.
- **Complexidade:** Média
- **Tempo estimado:** 4–5 dias úteis
- **Estado:** Parcial
- **Critérios de Aceitação:**
  - Venda à vista gera um pagamento integral.
  - Venda parcelada gera entrada e 1 a 6 prestações.
  - Última prestação absorve diferenças de arredondamento.
  - Plano não pode ser alterado após assinatura do contrato.

---

## FEATURE-011 — Registo de Pagamentos

- **Objetivo:** Registar pagamentos de entrada e prestações, associando valor, data, método e referência.
- **Prioridade:** Alta
- **Dependências:** FEATURE-010, RBAC, Auditoria.
- **Complexidade:** Média
- **Tempo estimado:** 4–6 dias úteis
- **Estado:** Parcial
- **Critérios de Aceitação:**
  - Pagamento exige contrato e prestação.
  - Valor pago deve ser maior que zero.
  - Valor pago não pode ser inferior ao valor devido.
  - Pagamento liquidado muda status para `paid`.
  - Operação respeita permissão `payments.create`.

---

## FEATURE-012 — Emissão de Recibos

- **Objetivo:** Gerar recibo automático para cada pagamento registado.
- **Prioridade:** Alta
- **Dependências:** FEATURE-011, Documentos (para PDF futuro).
- **Complexidade:** Média
- **Tempo estimado:** 3–5 dias úteis
- **Estado:** Parcial
- **Critérios de Aceitação:**
  - Cada pagamento registado gera recibo.
  - Recibo tem número único `RC-{ano}-{sequencial}`.
  - Recibo possui valor, data, utilizador emissor e status.
  - Recibo não pode existir sem pagamento.

---

## FEATURE-013 — Multas por Atraso

- **Objetivo:** Calcular multa automática de 15% sobre prestações em atraso.
- **Prioridade:** Alta
- **Dependências:** FEATURE-010, FEATURE-011, Parâmetros do Sistema.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Prestação vencida sem pagamento gera multa de 15%.
  - Multa é calculada separadamente do valor principal.
  - Pagamento em atraso exige valor principal + multa.
  - Percentual de multa vem de parâmetro configurável.

---

## FEATURE-014 — Quitação de Contrato

- **Objetivo:** Determinar automaticamente quando um contrato está integralmente pago e sincronizar workflow/lote.
- **Prioridade:** Alta
- **Dependências:** FEATURE-011, Workflow Engine, Lotes.
- **Complexidade:** Média
- **Tempo estimado:** 3–5 dias úteis
- **Estado:** Parcial
- **Critérios de Aceitação:**
  - Contrato é quitado quando soma de pagamentos cobre total + multas.
  - Workflow só avança para `paid_off` quando contrato está quitado.
  - Lote passa a `sold` após quitação.
  - Evento e auditoria são registados.

---

## FEATURE-015 — Estorno de Pagamentos

- **Objetivo:** Permitir estorno controlado de pagamentos registados, com aprovação e auditoria.
- **Prioridade:** Alta
- **Dependências:** FEATURE-011, Auditoria, RBAC.
- **Complexidade:** Alta
- **Tempo estimado:** 7–10 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Estorno exige Gerente ou Administrador.
  - Justificação obrigatória.
  - Recibo associado é marcado como cancelado.
  - Saldo do contrato é recalculado.
  - Operação gera auditoria imutável.

---

## FEATURE-016 — Caixa: Abertura e Fecho

- **Objetivo:** Controlar sessões de caixa para registo financeiro diário.
- **Prioridade:** Média
- **Dependências:** FEATURE-011, RBAC, Auditoria.
- **Complexidade:** Alta
- **Tempo estimado:** 8–12 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Caixa abre sessão com saldo inicial.
  - Apenas caixa aberto permite registo de recebimentos em numerário.
  - Fecho exige reconciliação do valor esperado e apurado.
  - Divergências exigem observação obrigatória.

---

## FEATURE-017 — Contas a Receber

- **Objetivo:** Exibir carteira de prestações pendentes, vencidas e pagas.
- **Prioridade:** Média
- **Dependências:** FEATURE-010, FEATURE-013.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Listagem mostra prestações por vencimento, cliente, contrato e estado.
  - Filtro por vencidas, próximas, pagas e em atraso.
  - Total em aberto e total vencido são calculados.
  - Exportação fica disponível para relatórios.

---

## FEATURE-018 — Despesas de Urbanização

- **Objetivo:** Registar despesas de urbanização por empreendimento e categoria.
- **Prioridade:** Média
- **Dependências:** Empreendimentos, Documentos, Relatórios.
- **Complexidade:** Média
- **Tempo estimado:** 5–8 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Despesa exige empreendimento, categoria, descrição, valor e data.
  - Documento comprovativo pode ser anexado.
  - Permissão de registo limitada a Gerente e Caixa.
  - Relatórios por empreendimento incluem despesas.

---

## FEATURE-019 — Dashboard Financeiro

- **Objetivo:** Apresentar KPIs financeiros operacionais para gestão.
- **Prioridade:** Média
- **Dependências:** FEATURE-011, FEATURE-013, FEATURE-017.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Dashboard mostra total contratado, recebido e em aberto.
  - Mostra inadimplência por período.
  - Mostra recebimentos por modalidade.
  - Acesso protegido por `reports.view` ou permissão financeira.

