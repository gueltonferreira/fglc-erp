# Changelog — FGLC ERP

Histórico de entregas baseado no estado do repositório e nas migrations Alembic.

O formato segue [Keep a Changelog](https://keepachangelog.com/). Versões alinhadas com fases de desenvolvimento.

---

## [Unreleased]

### Added
- **FEATURE-001 — Venda Completa de Lote** (`app/modules/sales/`):
  - Módulo de vendas com API `/api/v1/sales` (listagem, detalhe, contrato, pagamentos).
  - Criação de contrato com modalidades à vista e parcelada (1–6 prestações).
  - Geração automática de plano de pagamentos e recibos (`RC-{ano}-{seq}`).
  - Guards financeiros no workflow: entrada paga, contrato assinado, quitação total.
  - Effects de ciclo de vida do contrato (sign, activate, paid_off, cancel).
  - Migration 009: `contracts.workflow_instance_id`, `contracts.sale_modality`, `workflow_instances.contract_id`.
  - UI: páginas `/sales` e `/sales/:id`, componentes de contrato, pagamentos e progresso.
  - Testes: `test_sale_contract_service.py`, `test_sale_guards.py`.
  - Documentação: `docs/features/FEATURE-001-Venda-Lote.md`, `docs/MASTER_PLAN.md`, `docs/reports/feature-001.md`.
- Workflow Engine genérico (`app/modules/workflow/`) com camadas domain, application, infrastructure.
- Processo `sale_lot` com estados do ciclo de venda até `completed`.
- API genérica `/api/v1/workflow/instances` e facade `/api/v1/workflow/sales`.
- Tabelas `workflow_transition_documents` e `workflow_event_log` (migration 008).
- Campos de observações, localização e `subject_type`/`subject_id` em workflows.
- UI: `WorkflowPanel`, `WorkflowTimeline`, integração no detalhe do lead.
- Permissões `workflow.sales.*` no RBAC.

- Tooling de qualidade de código: Ruff, Black, mypy e pytest (`backend/pyproject.toml`, `backend/requirements-dev.txt`, `backend/tests/`).
- Tooling de qualidade no frontend: Prettier, ESLint + `eslint-config-prettier`, Vitest e scripts npm (`format`, `typecheck`, `test`).
- Git Hooks via `pre-commit` (`.pre-commit-config.yaml`) cobrindo backend e frontend.

### Changed
- `workflow_type` `sale` renomeado para `sale_lot` (alias mantido).
- Estado `down_payment_paid` renomeado para `entrada_recebida`.
- Estado terminal `duat_issued` seguido de `completed` no fluxo principal.
- `WorkflowTransition.reason` substituído por `observations`.

---

## [0.3.0] — CRM Comercial

### Added
- Módulo CRM (`app/modules/crm/`): leads, contactos, follow-ups, agenda, lembretes.
- Migration 006: tabelas `leads`, `commercial_contacts`, `commercial_follow_ups`, `commercial_agenda_events`, `commercial_reminders`.
- API `/api/v1/crm/*` com permissões dedicadas.
- Frontend: páginas Pipeline, Leads, Agenda; componentes `PipelineBoard`, `LeadCard`, `LeadDetailSheet`.
- Conversão automática lead → cliente (`POST /crm/leads/{id}/convert`).
- Pipeline Kanban com drag & drop e sincronização de estado.

---

## [0.2.0] — Workflow inicial (venda)

### Added
- Migration 007: `workflow_instances`, `workflow_transitions`.
- Integração: criação de workflow ao criar lead.
- Sincronização de estado lead/lote com transições de workflow.
- Escrita em `audit_logs` para `workflow.created` e `workflow.transition`.

---

## [0.1.0] — Operação imobiliária base

### Added
- CRUD API e UI: empreendimentos, clientes, lotes, utilizadores.
- Dashboard com contagens reais (`GET /dashboard/stats`).
- Migration 002: tabelas imobiliárias e financeiras (modelo).
- Migration 003: RBAC completo.
- Migration 004–005: soft delete, índices, `lot_type`.
- Design System (shadcn/ui, tokens, tema claro/escuro).
- Layout: sidebar, navbar, command menu, atalhos de teclado.
- Autenticação JWT com refresh automático no frontend.

---

## [0.0.1] — Fundação

### Added
- Estrutura monorepo `backend/` + `frontend/`.
- Docker Compose para desenvolvimento.
- Migration 001: `users`.
- Seed de utilizadores e perfis RBAC.
- OpenAPI em `/api/docs`.

---

## Notas

- Versões são indicativas; o projecto ainda não utiliza tags Git formais.
- Funcionalidades listadas em `docs/PRD.md` como "modelo sem API" não constam como Added até existirem endpoints.

---

## Planned

- Versionamento semântico com tags Git e releases.
- Entradas automáticas via CI a partir de pull requests.
- Secção de breaking changes quando existir `/api/v2`.
