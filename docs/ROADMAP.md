# Roadmap — FGLC ERP

> **Canonical:** [`docs/04_ROADMAP.md`](./04_ROADMAP.md) — RC1 phase status. This file is the historical development roadmap.

Roadmap alinhado com o **estado actual** do código. Itens sem implementação estão em **Planned**.

| Campo | Valor |
|-------|-------|
| Produto | FGLC ERP |
| Empreendimento piloto | Vila Cumbula |

---

## Legenda de estado

| Símbolo | Significado |
|---------|-------------|
| ✓ | Implementado |
| ◐ | Parcial |
| — | Não iniciado |

---

## Fase 0 — Fundação técnica

**Estado:** ✓ Concluída

| Entrega | Estado |
|---------|:------:|
| Docker Compose (db, backend, frontend) | ✓ |
| Autenticação JWT | ✓ |
| RBAC (roles, permissions, seed) | ✓ |
| Design System e layout base | ✓ |
| Migrations 001–005 | ✓ |
| React Query e providers | ✓ |

---

## Fase 1 — Operação imobiliária base

**Estado:** ◐ Parcial

| Entrega | Estado |
|---------|:------:|
| CRUD empreendimentos | ✓ |
| CRUD clientes | ✓ |
| CRUD lotes | ✓ |
| CRUD utilizadores | ✓ |
| Dashboard (contagens) | ✓ |
| Seed Vila Cumbula | — |
| Paginação real no frontend | ◐ |
| Auditoria activa em todos os CRUDs | — |
| Índices únicos parciais (soft delete) | ◐ |

---

## Fase 2 — CRM e workflow comercial

**Estado:** ◐ Parcial (FEATURE-001 concluída)

| Entrega | Estado |
|---------|:------:|
| Leads (CRUD) | ✓ |
| Pipeline Kanban | ✓ |
| Agenda comercial | ✓ |
| Contactos, follow-ups, lembretes | ✓ |
| Conversão lead → cliente | ✓ |
| Workflow Engine genérico | ✓ |
| Processo `sale_lot` (venda de lote) | ✓ |
| Integração workflow ↔ CRM ↔ lote | ✓ |
| UI workflow no detalhe do lead | ✓ |
| **FEATURE-001 — Venda Completa de Lote** | **✓** |
| API contratos + pagamentos + recibos | ✓ |
| UI dedicada de vendas (`/sales`) | ✓ |
| Guards financeiros no workflow | ✓ |
| Tabela `reservations` dedicada | — |
| Alertas de reserva (15 dias) | — |
| Histórico de preços de lote | — |
| Restrição de alteração de preço (só Admin) | — |

---

## Fase 2.1 — FEATURE-001 Venda Completa de Lote

**Estado:** ✓ Concluída

| Entrega | Estado |
|---------|:------:|
| Especificação `FEATURE-001-Venda-Lote.md` | ✓ |
| Migration 009 (ligação contrato ↔ workflow) | ✓ |
| Módulo `app/modules/sales/` | ✓ |
| API `/api/v1/sales` | ✓ |
| Contrato à vista e parcelado | ✓ |
| Plano de pagamentos automático | ✓ |
| Registo de pagamento + recibo | ✓ |
| Guards: entrada, contrato, quitação | ✓ |
| Páginas `/sales` e `/sales/:id` | ✓ |
| Testes automatizados | ✓ |

---

## Fase 3 — Financeiro

**Estado:** ◐ Parcial (base entregue em FEATURE-001)

| Entrega | Estado |
|---------|:------:|
| API CRUD contratos | ✓ (via módulo sales) |
| Plano de prestações | ✓ |
| Registo de pagamentos | ✓ |
| Emissão de recibos | ✓ |
| Integração pagamentos ↔ workflow | ✓ |
| Multas por atraso | — |
| Caixa (abertura/fecho) | — |
| KPIs financeiros no dashboard | — |

*Modelos ORM `contracts`, `payments`, `receipts` activos com API via `app/modules/sales/`.*

---

## Fase 4 — Documentos e despesas

**Estado:** — Planeada

| Entrega | Estado |
|---------|:------:|
| Upload e gestão de documentos | — |
| API documentos | — |
| Anexos obrigatórios por transição de workflow | ◐ (liga IDs; sem upload) |
| Despesas de urbanização | — |

---

## Fase 5 — GIS / Mapa

**Estado:** ✓ Concluída (Release 0.2)

| Entrega | Estado |
|---------|:------:|
| Módulo GIS (mapa vectorial SVG) | ✓ |
| Dossiê digital por lote | ✓ |
| Pesquisa e filtros (código, cliente, quadra, estado) | ✓ |
| Zoom, pan, selecção múltipla | ✓ |
| Sistema de temas por estado | ✓ |
| Importação GeoJSON (geometrias) | ✓ |
| Parsers SVG/DXF (arquitectura) | ✓ |
| Permissão `map.view` | ✓ |
| Coordenadas JSONB em lotes | ✓ |

---

## Fase 6 — Portal do cliente

**Estado:** — Planeada

| Entrega | Estado |
|---------|:------:|
| Autenticação de cliente | — |
| Consulta de contratos e pagamentos | — |
| Download de documentos | — |

---

## Evolução do Workflow Engine

**Estado:** ◐ Em curso

| Entrega | Estado |
|---------|:------:|
| Kernel genérico (domain/application/infrastructure) | ✓ |
| Definição `sale_lot` | ✓ |
| Event log (`workflow_event_log`) | ✓ |
| Notificações assíncronas | — (stub) |
| Definições persistidas em BD | — |
| Processos: DUAT, titularidade, arrendamento, obras, atendimento | — |
| Sub-workflows e tarefas paralelas | — |

---

## Qualidade e operações

| Entrega | Estado |
|---------|:------:|
| Testes automatizados (backend) | ◐ |
| Testes automatizados (frontend) | ◐ |
| CI/CD | — |
| Monitorização e logs estruturados | — |

---

## Planned — visão 2026

```text
Q1 2026   Fundação + Operação base + CRM/Workflow     ◐
Q2 2026   Reservas formais + início Financeiro        —
Q3 2026   Documentos + GIS                            —
Q4 2026   Portal cliente + relatórios executivos      —
```

Prioridade imediata sugerida (sem alterar este documento como compromisso):

1. Estabilizar Workflow Engine como componente central.
2. Módulo financeiro (contratos/pagamentos).
3. Reservas formais e regras de preço.
4. Documentos e auditoria completa.
