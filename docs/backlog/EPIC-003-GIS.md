# EPIC-003 — GIS

| Campo | Valor |
|-------|-------|
| Produto | FGLC Platform |
| Épico | GIS |
| Objetivo do épico | Visualizar e gerir lotes georreferenciados em mapa para apoio comercial e operacional |
| Estado geral | Planeado |
| Prioridade | Média |

---

## FEATURE-020 — Mapa de Empreendimentos

- **Objetivo:** Exibir empreendimentos num mapa com localização, estado e resumo operacional.
- **Prioridade:** Média
- **Dependências:** Empreendimentos, permissões `map.view`, coordenadas geográficas.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Mapa mostra empreendimentos activos.
  - Cada empreendimento possui marcador com nome, localização e estado.
  - Clique no marcador abre resumo do empreendimento.
  - Acesso protegido por `map.view`.

---

## FEATURE-021 — Mapa de Lotes

- **Objetivo:** Visualizar lotes de um empreendimento com cor por estado comercial.
- **Prioridade:** Alta
- **Dependências:** Lotes, Empreendimentos, `lots.coordinates`, GIS base.
- **Complexidade:** Alta
- **Tempo estimado:** 8–12 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Lotes aparecem no mapa do empreendimento.
  - Cores representam `available`, `reserved`, `in_payment`, `sold`, `blocked`.
  - Clique no lote mostra área, preço, estado e acções permitidas.
  - Filtros por estado e tipo de lote funcionam.

---

## FEATURE-022 — Editor de Coordenadas de Lote

- **Objetivo:** Permitir que utilizadores autorizados registem ou editem polígonos/coordenadas de lote.
- **Prioridade:** Média
- **Dependências:** FEATURE-021, Lotes, RBAC.
- **Complexidade:** Alta
- **Tempo estimado:** 8–10 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Utilizador autorizado edita coordenadas de lote.
  - Coordenadas são guardadas no campo JSONB existente.
  - Alteração gera auditoria.
  - Lote sem coordenadas é identificado no sistema.

---

## FEATURE-023 — Filtros GIS Comerciais

- **Objetivo:** Apoiar a equipa comercial na procura de lotes por disponibilidade, preço, área e tipo.
- **Prioridade:** Média
- **Dependências:** FEATURE-021, Lotes.
- **Complexidade:** Média
- **Tempo estimado:** 4–6 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Filtros por estado, preço mínimo/máximo, área e tipo.
  - Resultados no mapa actualizam em tempo real.
  - Contador de lotes por estado aparece no painel.
  - Filtros podem ser limpos.

---

## FEATURE-024 — Camadas do Mapa

- **Objetivo:** Gerir camadas visuais do mapa, como quadras, vias, infraestrutura e limites do empreendimento.
- **Prioridade:** Baixa
- **Dependências:** FEATURE-020, dados GIS externos ou cadastro interno.
- **Complexidade:** Alta
- **Tempo estimado:** 10–15 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Utilizador alterna camadas do mapa.
  - Camadas podem ser activadas/desactivadas sem perder filtros.
  - Limite do empreendimento é visível.
  - Camadas respeitam permissões.

---

## FEATURE-025 — Reserva a partir do Mapa

- **Objetivo:** Permitir iniciar reserva/venda directamente a partir de um lote disponível no mapa.
- **Prioridade:** Média
- **Dependências:** FEATURE-002, FEATURE-021, Workflow `sale_lot`, CRM.
- **Complexidade:** Alta
- **Tempo estimado:** 7–10 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Lote disponível permite iniciar reserva.
  - Lote reservado/vendido não permite nova reserva.
  - Reserva iniciada no mapa aparece no CRM/workflow.
  - Acção respeita permissões comerciais.

---

## FEATURE-026 — Dashboard GIS

- **Objetivo:** Apresentar indicadores visuais do mapa para gestão comercial e operacional.
- **Prioridade:** Baixa
- **Dependências:** FEATURE-021, Relatórios.
- **Complexidade:** Média
- **Tempo estimado:** 4–6 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Mostra lotes por estado em mapa e resumo numérico.
  - Mostra percentagem de ocupação/venda por empreendimento.
  - Dados respeitam filtros aplicados.
  - Exportação de visão GIS fica disponível para relatórios futuros.

