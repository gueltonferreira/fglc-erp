# Base de Dados — FGLC ERP

Documentação do modelo de dados **implementado** (migrations Alembic 001–008).

| Campo | Valor |
|-------|-------|
| SGBD | PostgreSQL 16 |
| ORM | SQLAlchemy 2.0 (async) |
| Migrations | Alembic (`backend/alembic/versions/`) |

---

## 1. Princípios

### Timestamps e soft delete

Tabelas de negócio incluem:

| Coluna | Tipo | Descrição |
|--------|------|-----------|
| `id` | UUID | Chave primária |
| `created_at` | TIMESTAMPTZ | Criação |
| `updated_at` | TIMESTAMPTZ | Última actualização |
| `deleted_at` | TIMESTAMPTZ NULL | Soft delete (`NULL` = activo) |

### Moeda

Valores monetários: `NUMERIC(14, 2)` em Metical (Mt).

### Cadeia imobiliária principal

```text
developments → lots → contracts → payments → receipts
```

Contratos ligam-se ao empreendimento **via lote** (sem `development_id` directo no contrato).

---

## 2. Migrations

| Revision | Ficheiro | Conteúdo |
|----------|----------|----------|
| 001 | `001_create_users_table.py` | `users` |
| 002 | `002_create_real_estate_erp_tables.py` | `developments`, `clients`, `lots`, `contracts`, `payments`, `receipts`, `documents`, `audit_logs` |
| 003 | `003_create_roles_rbac.py` | `roles`, `permissions`, `role_permissions`, `user_permissions` |
| 004 | `004_soft_delete_indexes_normalization.py` | Índices e normalização |
| 005 | `005_add_lot_type.py` | Coluna `lot_type` em `lots` |
| 006 | `006_create_crm_tables.py` | CRM comercial |
| 007 | `007_create_workflow_tables.py` | Workflow inicial |
| 008 | `008_evolve_workflow_engine.py` | Workflow genérico, documentos em transição, event log |

---

## 3. Tabelas implementadas

### 3.1 Identity

| Tabela | Descrição |
|--------|-----------|
| `users` | Utilizadores do sistema |
| `roles` | Perfis (`administrador`, `gerente`, `comercial`, `caixa`) |
| `permissions` | Permissões granulares por módulo |
| `role_permissions` | N:N perfil ↔ permissão |
| `user_permissions` | Overrides por utilizador |

### 3.2 Real Estate

| Tabela | API | Descrição |
|--------|:---:|-----------|
| `developments` | Sim | Empreendimentos |
| `clients` | Sim | Clientes |
| `lots` | Sim | Lotes por empreendimento |
| `contracts` | Não | Modelo ORM apenas |
| `payments` | Não | Modelo ORM apenas |
| `receipts` | Não | Modelo ORM apenas |
| `documents` | Não | Modelo ORM; anexável a transições de workflow |
| `audit_logs` | Não | Escrita parcial via workflow |

**Estados de lote** (campo `status`): `available`, `reserved`, `in_payment`, `sold`, `blocked`.

### 3.3 CRM (migration 006)

| Tabela | Descrição |
|--------|-----------|
| `leads` | Leads comerciais (`lead_number`, origem, orçamento, estado, `client_id`) |
| `commercial_contacts` | Histórico de contactos por lead |
| `commercial_follow_ups` | Follow-ups com data limite |
| `commercial_agenda_events` | Eventos de agenda |
| `commercial_reminders` | Lembretes por utilizador/lead |

### 3.4 Workflow (migrations 007–008)

| Tabela | Descrição |
|--------|-----------|
| `workflow_instances` | Instância de processo (`workflow_type`, `current_state`, `subject_type`, `subject_id`, contexto lead/lote/cliente) |
| `workflow_transitions` | Histórico imutável de transições |
| `workflow_transition_documents` | Documentos anexados a uma transição |
| `workflow_event_log` | Outbox de eventos de domínio |

**Índice único parcial:** uma instância activa por `(workflow_type, subject_type, subject_id)` enquanto `current_state` não for `completed` ou `cancelled`.

---

## 4. Diagrama ER — implementado

```mermaid
erDiagram
    USERS ||--o{ LEADS : owns
    DEVELOPMENTS ||--o{ LEADS : interests
    LEADS ||--o| CLIENTS : converts_to
    LEADS ||--o{ WORKFLOW_INSTANCES : subject
    WORKFLOW_INSTANCES ||--o{ WORKFLOW_TRANSITIONS : has
    WORKFLOW_TRANSITIONS ||--o{ WORKFLOW_TRANSITION_DOCUMENTS : attaches
    DOCUMENTS ||--o{ WORKFLOW_TRANSITION_DOCUMENTS : referenced_by

    DEVELOPMENTS ||--o{ LOTS : contains
    WORKFLOW_INSTANCES }o--|| LOTS : context
    WORKFLOW_INSTANCES }o--|| CLIENTS : context

    CLIENTS ||--o{ CONTRACTS : signs
    LOTS ||--o{ CONTRACTS : sold_by
    CONTRACTS ||--o{ PAYMENTS : schedules
    PAYMENTS ||--o{ RECEIPTS : issues

    ROLES ||--o{ USERS : assigned
    ROLES ||--o{ ROLE_PERMISSIONS : has
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : grants
```

---

## 5. Campos relevantes — workflow_instances

| Coluna | Tipo | Notas |
|--------|------|-------|
| `reference_number` | VARCHAR(50) | Ex.: `WF-2026-0001` |
| `workflow_type` | VARCHAR(50) | `sale_lot` |
| `current_state` | VARCHAR(50) | Estado actual |
| `subject_type` | VARCHAR(80) | Ex.: `lead` |
| `subject_id` | UUID | ID do aggregate |
| `version` | INT | Controlo de versão (optimistic) |
| `context_json` | JSONB | Contexto adicional |
| `lead_id`, `client_id`, `lot_id`, `development_id` | UUID | Denormalizado para venda |
| `completed_at`, `cancelled_at`, `cancelled_reason` | — | Estados terminais |

---

## 6. Campos relevantes — workflow_transitions

| Coluna | Tipo | Notas |
|--------|------|-------|
| `from_state`, `to_state` | VARCHAR(50) | Par de estados |
| `user_id` | UUID | Quem executou |
| `transitioned_at` | TIMESTAMPTZ | Quando |
| `observations` | TEXT | Observações |
| `location_label` | VARCHAR(255) | Localização textual |
| `latitude`, `longitude` | NUMERIC | Coordenadas |
| `metadata_json` | JSONB | Metadados livres |

---

## Planned

Tabelas documentadas em versões anteriores mas **ainda não criadas**:

- `reservations`, `lot_price_history`, `lot_history`, `reservation_alerts`
- `urbanization_expenses`
- `client_portal_users`
- Definições de workflow persistidas (`workflow_definitions`, `workflow_definition_states`)
- Índices únicos parciais completos (`WHERE deleted_at IS NULL`) em todas as entidades

Ver secção "Planeado" em `docs/DATABASE.md` (histórico) ou `docs/ROADMAP.md` para cronograma.
