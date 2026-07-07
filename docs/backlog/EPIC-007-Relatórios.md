# EPIC-007 — Relatórios

| Campo | Valor |
|-------|-------|
| Produto | FGLC Platform |
| Épico | Relatórios |
| Objetivo do épico | Disponibilizar relatórios operacionais, comerciais, financeiros e executivos para tomada de decisão |
| Estado geral | Parcial |
| Prioridade | Média |

---

## FEATURE-055 — Dashboard Executivo

- **Objetivo:** Consolidar indicadores principais da plataforma em visão executiva.
- **Prioridade:** Alta
- **Dependências:** Comercial, Financeiro, Lotes, Clientes.
- **Complexidade:** Média
- **Tempo estimado:** 6–8 dias úteis
- **Estado:** Parcial
- **Critérios de Aceitação:**
  - Dashboard mostra clientes, lotes, vendas e receitas.
  - KPIs são filtráveis por período e empreendimento.
  - Apenas perfis autorizados acedem.
  - Dados são calculados a partir de fontes reais.

---

## FEATURE-056 — Relatório Comercial

- **Objetivo:** Apresentar performance comercial por lead, vendedor, estado e empreendimento.
- **Prioridade:** Alta
- **Dependências:** CRM, Workflow, Vendas.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Relatório mostra leads criados, convertidos e perdidos.
  - Mostra funil por estado.
  - Mostra conversão por vendedor.
  - Exportação para CSV/PDF é suportada.

---

## FEATURE-057 — Relatório de Vendas de Lote

- **Objetivo:** Apresentar vendas por lote, cliente, contrato, estado e valor.
- **Prioridade:** Alta
- **Dependências:** FEATURE-001, Lotes, Contratos, Workflow.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Relatório lista vendas em curso, concluídas e canceladas.
  - Filtros por empreendimento, estado, vendedor e período.
  - Mostra valor contratado e valor recebido.
  - Exportação respeita permissões.

---

## FEATURE-058 — Relatório Financeiro

- **Objetivo:** Consolidar valores contratados, recebidos, pendentes e vencidos.
- **Prioridade:** Alta
- **Dependências:** EPIC-002 Financeiro.
- **Complexidade:** Alta
- **Tempo estimado:** 8–10 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Mostra total contratado, recebido e saldo em aberto.
  - Separa valores vencidos e a vencer.
  - Mostra pagamentos por método.
  - Exportação inclui filtros aplicados.

---

## FEATURE-059 — Relatório de Inadimplência

- **Objetivo:** Identificar clientes e contratos com prestações vencidas.
- **Prioridade:** Alta
- **Dependências:** FEATURE-013, FEATURE-017.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Lista prestações vencidas por cliente e contrato.
  - Mostra dias de atraso e multa calculada.
  - Filtros por período e empreendimento.
  - Pode exportar para cobrança.

---

## FEATURE-060 — Relatório de Lotes

- **Objetivo:** Apresentar inventário de lotes por empreendimento, estado, tipo, área e preço.
- **Prioridade:** Média
- **Dependências:** Lotes, Empreendimentos.
- **Complexidade:** Baixa
- **Tempo estimado:** 3–5 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Relatório lista lotes por estado.
  - Mostra totais por empreendimento.
  - Filtros por tipo, quadra/bloco e estado.
  - Exportação para CSV é suportada.

---

## FEATURE-061 — Relatório de Reservas

- **Objetivo:** Monitorar reservas activas, expiradas, convertidas e canceladas.
- **Prioridade:** Média
- **Dependências:** FEATURE-002, FEATURE-003.
- **Complexidade:** Média
- **Tempo estimado:** 4–6 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Relatório mostra reservas por status.
  - Destaca reservas próximas de expirar.
  - Mostra vendedor responsável.
  - Exportação está disponível.

---

## FEATURE-062 — Relatório de Documentos

- **Objetivo:** Acompanhar documentos carregados, pendentes e obrigatórios por processo.
- **Prioridade:** Média
- **Dependências:** EPIC-006 Documentos.
- **Complexidade:** Média
- **Tempo estimado:** 4–6 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Lista documentos por tipo e entidade.
  - Identifica documentos obrigatórios pendentes.
  - Filtros por cliente, contrato, workflow e período.
  - Exportação respeita permissões.

---

## FEATURE-063 — Relatório de Auditoria

- **Objetivo:** Permitir análise de operações críticas registadas em auditoria.
- **Prioridade:** Média
- **Dependências:** FEATURE-038, FEATURE-039.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Relatório filtra por utilizador, acção, entidade e período.
  - Mostra detalhe de valores antigos e novos.
  - Exportação é restrita a perfis autorizados.
  - Logs permanecem imutáveis.

---

## FEATURE-064 — Exportação CSV/PDF

- **Objetivo:** Padronizar exportação de relatórios em CSV e PDF.
- **Prioridade:** Média
- **Dependências:** Relatórios base, Documentos.
- **Complexidade:** Média
- **Tempo estimado:** 5–8 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Relatórios suportam exportação CSV.
  - Relatórios executivos suportam PDF.
  - Exportação inclui filtros aplicados e data de geração.
  - Permissões são verificadas antes da exportação.

---

## FEATURE-065 — Relatórios Agendados

- **Objetivo:** Permitir agendamento de relatórios periódicos por email ou painel interno.
- **Prioridade:** Baixa
- **Dependências:** FEATURE-064, Notificações, Administração.
- **Complexidade:** Alta
- **Tempo estimado:** 8–12 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Utilizador autorizado agenda relatório diário/semanal/mensal.
  - Relatório é gerado automaticamente.
  - Falhas de geração são registadas.
  - Agendamentos podem ser editados ou desactivados.

---

## FEATURE-066 — Métricas de Workflow

- **Objetivo:** Medir tempo médio por estado, gargalos e taxa de conclusão dos processos.
- **Prioridade:** Média
- **Dependências:** Workflow Engine, `workflow_transitions`, Relatórios.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Mostra tempo médio por estado.
  - Mostra quantidade de processos por estado.
  - Identifica processos parados há mais de X dias.
  - Filtros por workflow type e período.

