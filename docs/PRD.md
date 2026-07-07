# PRD — FGLC ERP

**Product Requirements Document** — reflecte apenas funcionalidades **implementadas** e limitações conhecidas.

| Campo | Valor |
|-------|-------|
| Produto | FGLC ERP |
| Versão do documento | 2.0 |
| Estado | Em desenvolvimento |
| Empreendimento piloto | Vila Cumbula |

---

## 1. Resumo do produto

ERP imobiliário web para a FGLC Grupo, com autenticação, gestão de empreendimentos/clientes/lotes, CRM comercial e motor de workflow para o ciclo de venda de lotes.

---

## 2. Utilizadores e perfis

| Perfil | Código | Implementado |
|--------|--------|:------------:|
| Administrador | `administrador` | Sim |
| Gerente | `gerente` | Sim |
| Comercial | `comercial` | Sim |
| Caixa | `caixa` | Sim (perfil RBAC; módulo caixa não activo) |

Utilizadores seed: `admin@fglc.com`, `gerente@fglc.com`, `comercial@fglc.com`, `caixa@fglc.com` (ver `README.md`).

---

## 3. Funcionalidades implementadas

### 3.1 Autenticação e identidade

- Login com JWT (access + refresh token).
- Renovação automática de token no frontend (interceptor Axios).
- Endpoint de perfil e permissões do utilizador autenticado.
- CRUD de utilizadores com atribuição de perfil.
- Listagem de perfis e permissões (RBAC seed via `seed_rbac`).

### 3.2 Empreendimentos

- Listar, criar, editar e eliminar (soft delete) empreendimentos.
- Campos: código, nome, localização, área, estado, datas, activo.

### 3.3 Clientes

- CRUD completo com `client_number` automático (`CLI-XXXX` na conversão de lead).
- Pesquisa e paginação na API.

### 3.4 Lotes

- CRUD por empreendimento: número, quadra/bloco, tipo, área, preço, estado.
- Filtros por empreendimento, estado e pesquisa.
- Estados usados no código: `available`, `reserved`, `in_payment`, `sold`, `blocked`.
- Sincronização de estado com workflow de venda (reserva, pagamento, cancelamento).

### 3.5 Dashboard

Contagens reais via `GET /api/v1/dashboard/stats`:

- Empreendimentos activos
- Clientes activos
- Lotes (total, disponíveis, vendidos, reservados)
- Utilizadores activos

### 3.6 CRM Comercial

| Funcionalidade | API | UI |
|----------------|:---:|:--:|
| Leads (CRUD) | Sim | `/crm/leads` |
| Pipeline Kanban (drag & drop) | Sim | `/crm/pipeline` |
| Conversão lead → cliente | Sim | Detalhe do lead |
| Contactos por lead | Sim | Detalhe do lead |
| Follow-ups | Sim | Detalhe do lead |
| Lembretes | Sim | Detalhe do lead |
| Agenda comercial | Sim | `/crm/agenda` |

Estados de lead: `new`, `contacted`, `visit_scheduled`, `negotiation`, `reservation`, `converted`, `lost`.

Origens: `website`, `referral`, `walk_in`, `social_media`, `phone`, `event`, `other`.

Ao criar lead, inicia-se automaticamente um workflow `sale_lot` associado.

### 3.7 Workflow Engine — Venda de Lote

Processo registado como `sale_lot` (alias legado: `sale`).

Estados do fluxo principal:

`Lead → Qualificado → Visita Agendada → Reserva → Entrada Recebida → Contrato Assinado → Em Pagamento → Quitado → Lote Entregue → DUAT Emitido → Concluído`

Estado terminal alternativo: `cancelled` (com observações obrigatórias).

Cada transição regista:

- Data e utilizador
- Observações
- Localização opcional (latitude, longitude, label)
- Documentos anexados (IDs de documentos existentes)
- Entrada em `audit_logs` e `workflow_event_log`

API disponível:

- Genérica: `/api/v1/workflow/instances`, `/api/v1/workflow/definitions`
- Facade venda: `/api/v1/workflow/sales`

UI: painel de workflow no detalhe do lead (`WorkflowPanel`).

**Nota:** estados financeiros são transições manuais autorizadas por permissão; não existe módulo de pagamentos integrado.

### 3.8 Interface

- Layout: sidebar recolhível, navbar, breadcrumb.
- Command menu (⌘K) e atalhos de teclado.
- Design System documentado em `docs/UI_GUIDELINES.md`.
- Tema claro/escuro.
- Rotas protegidas por permissão (`Can`, `ProtectedRoute`).

---

## 4. Modelos de dados existentes sem API/UI

As seguintes tabelas existem nas migrations e modelos ORM, mas **não têm endpoints nem ecrãs**:

- `contracts`
- `payments`
- `receipts`
- `documents` (upload/gestão)
- `audit_logs` (escrita parcial via workflow; sem UI de consulta)

---

## 5. Permissões

Definidas em `backend/app/core/permissions.py`. Módulos com permissões activas na API:

`dashboard`, `users`, `roles`, `developments`, `clients`, `lots`, `crm` (leads, agenda, contactos, follow-ups, lembretes), `workflow` (sales).

Permissões para `contracts`, `payments`, `receipts`, `documents`, `map`, `cash`, `reports`, `audit` existem no RBAC mas **sem implementação de API correspondente**.

---

## 6. Requisitos não funcionais (implementados)

| Requisito | Estado |
|-----------|--------|
| API REST documentada (OpenAPI) | Sim — `/api/docs` |
| Soft delete em entidades de negócio | Sim |
| Paginação na API (`skip`, `limit`) | Sim |
| Docker Compose para desenvolvimento | Sim |
| Migrations Alembic (001–008) | Sim |

---

## 7. Limitações conhecidas

- Sem seed automático da Vila Cumbula.
- Auditoria global (`audit_logs`) não activa em todos os CRUDs.
- Índices únicos parciais para soft delete não aplicados em todas as tabelas.
- Paginação no frontend limitada em algumas listagens.
- Workflow acoplado ao domínio de venda (lead/lote/cliente) em parte do serviço de aplicação.
- `RowActions` sem verificação granular de permissão por acção.

---

## Planned

Ver `docs/ROADMAP.md` para o plano de implementação das fases seguintes: reservas formais, financeiro, documentos, GIS, portal do cliente e evolução do Workflow Engine como componente central.
