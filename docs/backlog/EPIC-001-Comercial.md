# EPIC-001 — Comercial

| Campo | Valor |
|-------|-------|
| Produto | FGLC Platform |
| Épico | Comercial |
| Objetivo do épico | Gerir o ciclo comercial imobiliário desde o lead até à venda completa de lote |
| Estado geral | Parcial |
| Prioridade | Alta |

---

## FEATURE-001 — Venda Completa de Lote

- **Objetivo:** Permitir a venda completa de um lote, integrando lead, cliente, lote, workflow, contrato, pagamentos e recibos.
- **Prioridade:** Alta
- **Dependências:** Workflow Engine `sale_lot`, CRM, Clientes, Lotes, Contratos, Pagamentos, Recibos, RBAC.
- **Complexidade:** Alta
- **Tempo estimado:** 9–10 dias úteis
- **Estado:** Especificada / Em validação
- **Critérios de Aceitação:**
  - Utilizador autorizado lista vendas em `/sales`.
  - Detalhe da venda mostra workflow, contrato, pagamentos e resumo financeiro.
  - Contrato à vista ou parcelado pode ser criado a partir de uma venda.
  - Pagamentos geram recibo.
  - Workflow bloqueia avanço para estados financeiros sem pré-requisitos.
  - Cancelamento liberta lote e encerra venda com observação obrigatória.

---

## FEATURE-002 — Reservas Formais

- **Objetivo:** Criar entidade formal de reserva, separada do estado `reservation` do workflow, com validade, vendedor responsável e auditoria.
- **Prioridade:** Alta
- **Dependências:** FEATURE-001, Workflow Engine, Lotes, Clientes, CRM.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Reserva bloqueia lote disponível.
  - Reserva possui cliente, lote, vendedor, data de criação, validade opcional e notas.
  - Cancelamento ou expiração liberta o lote.
  - Reserva convertida em contrato encerra a reserva.
  - Não é possível criar reserva duplicada para o mesmo lote.

---

## FEATURE-003 — Alertas de Reserva

- **Objetivo:** Alertar vendedores sobre reservas activas a cada 15 dias, conforme regra `reservation_alert_days`.
- **Prioridade:** Alta
- **Dependências:** FEATURE-002, CRM Reminders, Dashboard.
- **Complexidade:** Média
- **Tempo estimado:** 3–5 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Reserva activa gera alerta periódico.
  - Alerta é visível para o vendedor responsável.
  - Alertas cessam quando reserva é convertida, cancelada ou expirada.
  - Dashboard mostra reservas próximas de vencimento.

---

## FEATURE-004 — Pipeline Comercial Avançado

- **Objetivo:** Melhorar o pipeline comercial com filtros, métricas de conversão, responsáveis e melhor integração com workflow.
- **Prioridade:** Média
- **Dependências:** CRM existente, Workflow Engine, Dashboard.
- **Complexidade:** Média
- **Tempo estimado:** 4–6 dias úteis
- **Estado:** Parcial
- **Critérios de Aceitação:**
  - Pipeline filtra por vendedor, empreendimento, estado e período.
  - Cada coluna mostra contagem e valor potencial.
  - Mudanças no pipeline respeitam guards do workflow.
  - Métricas de conversão são calculadas por período.

---

## FEATURE-005 — Histórico Comercial do Cliente

- **Objetivo:** Consolidar contactos, follow-ups, visitas, reservas, vendas e cancelamentos no perfil do cliente.
- **Prioridade:** Média
- **Dependências:** CRM, Clientes, Workflow, Vendas.
- **Complexidade:** Média
- **Tempo estimado:** 4–5 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Cliente mostra timeline comercial unificada.
  - Timeline inclui leads convertidos, contactos, visitas e vendas.
  - Histórico é apenas leitura para perfis sem permissão de edição.
  - Eventos importantes são ordenados cronologicamente.

---

## FEATURE-006 — Gestão de Visitas Comerciais

- **Objetivo:** Controlar visitas agendadas a empreendimentos e lotes, com resultado e próximo passo.
- **Prioridade:** Média
- **Dependências:** CRM Agenda, Leads, Lotes, Workflow.
- **Complexidade:** Média
- **Tempo estimado:** 4–6 dias úteis
- **Estado:** Parcial
- **Critérios de Aceitação:**
  - Visita pode ser associada a lead, lote e empreendimento.
  - Resultado da visita pode actualizar o estado do lead.
  - Visitas aparecem na agenda comercial.
  - Visita concluída gera follow-up.

---

## FEATURE-007 — Transferência de Titularidade

- **Objetivo:** Criar processo comercial/jurídico para transferir titularidade de lote entre clientes.
- **Prioridade:** Média
- **Dependências:** Workflow Engine evoluído, Clientes, Lotes, Contratos, Documentos.
- **Complexidade:** Alta
- **Tempo estimado:** 10–15 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Processo identifica titular actual, novo titular e lote.
  - Exige documentos obrigatórios.
  - Apenas perfis autorizados aprovam transferência.
  - Histórico de titularidade fica rastreável.
  - Workflow próprio controla estados do processo.

---

## FEATURE-008 — Atendimento Comercial

- **Objetivo:** Criar fluxo simples para solicitações comerciais de clientes e interessados.
- **Prioridade:** Baixa
- **Dependências:** Clientes, Leads, Workflow Engine.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Solicitação possui tipo, prioridade, responsável e estado.
  - Atendimento pode ser associado a lead ou cliente.
  - Histórico de interações é preservado.
  - Atendimento concluído exige resultado.

