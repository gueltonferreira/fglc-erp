# Release Notes — FGLC ERP v1.0.0-beta

| Campo | Valor |
|-------|-------|
| **Versão** | 1.0.0-beta |
| **Codename** | Vila Cumbula |
| **Data** | 11 Julho 2026 |
| **Estado** | Beta interna — homologação comercial concluída |
| **Empreendimento piloto** | Vila Cumbula (Moçambique) |
| **Moeda** | Metical (Mt) |

---

## Sumário executivo

A versão **1.0.0-beta** consolida o **módulo comercial completo** do FGLC ERP: CRM, workflow de venda de lote, reservas, contratos, pagamentos, recibos, motor financeiro, documentação pós-venda, serviços pós-venda e **mapa operacional GIS** como interface central do empreendimento.

Esta release **não introduz novas funcionalidades comerciais**. Marca o encerramento formal da fase comercial e estabelece a linha de base para manutenção, correções e evoluções futuras sob política de regressão estrita.

---

## Política de alterações (módulo comercial)

Qualquer alteração futura ao módulo comercial **deve obrigatoriamente**:

1. **Passar todos os testes existentes** — backend (`pytest`) e frontend (`vitest`).
2. **Adicionar testes de regressão** quando corrigir bugs ou alterar comportamento observável.
3. **Não alterar regras de negócio** documentadas em [`BUSINESS_RULES.md`](./BUSINESS_RULES.md) sem aprovação formal de Product Owner.
4. **Manter compatibilidade com a versão Beta** — contratos de API, estados de workflow, mapeamento lote↔workflow e esquemas de dados estáveis.
5. **Executar E2E seguro** antes de merge em ambientes partilhados:

```bash
cd backend && PYTHONPATH=. python scripts/run_e2e_safe.py
```

6. **Não executar scripts E2E destrutivos** na base operacional `fglc_erp` (ver [`backend/docs/E2E_TESTING.md`](../backend/docs/E2E_TESTING.md)).

---

## Funcionalidades implementadas

### Identidade e plataforma

| Funcionalidade | Estado |
|----------------|:------:|
| Autenticação JWT (access + refresh) | ✓ |
| RBAC granular (roles + permissions) | ✓ |
| Gestão de utilizadores | ✓ |
| Design System (shadcn/ui, tema claro/escuro) | ✓ |
| Layout operacional (sidebar, navbar, atalhos) | ✓ |
| Docker Compose (db, backend, frontend) | ✓ |

### Operação imobiliária

| Funcionalidade | Estado |
|----------------|:------:|
| CRUD empreendimentos | ✓ |
| CRUD clientes | ✓ |
| CRUD lotes (multi-empreendimento) | ✓ |
| Dashboard operacional (contagens) | ✓ |
| Importação de lotes (Excel) | ✓ |
| Formato de dimensão e área (ex.: 30 × 40 m) | ✓ |

### CRM comercial

| Funcionalidade | Estado |
|----------------|:------:|
| Leads (CRUD, numeração, origem) | ✓ |
| Pipeline Kanban (drag & drop) | ✓ |
| Agenda comercial | ✓ |
| Contactos, follow-ups, lembretes | ✓ |
| Conversão lead → cliente | ✓ |
| Integração automática lead → workflow | ✓ |

### Workflow comercial — `sale_lot`

| Funcionalidade | Estado |
|----------------|:------:|
| Workflow Engine genérico (domain/application/infrastructure) | ✓ |
| Processo oficial `sale_lot` (venda de lote) | ✓ |
| Guards comerciais e financeiros | ✓ |
| Effects de sincronização lead/lote | ✓ |
| Histórico de transições + auditoria + event log | ✓ |
| UI dedicada (`DealWorkflowHub`, timeline) | ✓ |
| Caminhos à vista e parcelado | ✓ |
| Associação lote ↔ negócio | ✓ |
| Protecção contra abuso de transições | ✓ |

### Vendas, contratos e reservas

| Funcionalidade | Estado |
|----------------|:------:|
| Módulo de vendas (`/sales`, `/sales/:id`) | ✓ |
| API `/api/v1/sales` | ✓ |
| Reservas formais (`/reservations`) | ✓ |
| Contratos (`/contracts`) | ✓ |
| Contrato à vista e parcelado (1–6 prestações) | ✓ |
| Plano de pagamentos automático | ✓ |
| Registo de pagamentos + recibos (`RC-{ano}-{seq}`) | ✓ |
| Guards: entrada, contrato assinado, quitação | ✓ |

### Financeiro

| Funcionalidade | Estado |
|----------------|:------:|
| Motor financeiro (prestações, juros, saldo) | ✓ |
| Renegociação e quitação antecipada | ✓ |
| Reversão de pagamentos (controlada) | ✓ |
| Dashboard financeiro (KPIs básicos) | ✓ |
| Integração pagamentos ↔ workflow | ✓ |

### Documentação e pós-venda

| Funcionalidade | Estado |
|----------------|:------:|
| Registo documental por negócio/lote | ✓ |
| Upload de ficheiros (documentação) | ✓ |
| Serviços pós-venda (DUAT, certidões, etc.) | ✓ |
| Permissões RBAC sincronizadas | ✓ |

### GIS — interface operacional oficial

| Funcionalidade | Estado |
|----------------|:------:|
| Mapa interactivo (`/map`) — centro operacional do empreendimento | ✓ |
| Polígono = lote ERP (`lot_id`) | ✓ |
| Dossiê digital completo ao clique | ✓ |
| Pesquisa: lote, cliente, telefone, contrato, estado, quadra, dimensão | ✓ |
| Auto-centragem e destaque no mapa | ✓ |
| Painel lateral instantâneo (sem reload) | ✓ |
| Cores oficiais por estado (verde/azul/amarelo/vermelho/cinzento) | ✓ |
| Sincronização em tempo real (poll 5 s + invalidação pós-workflow) | ✓ |
| Virtualização espacial (10 000+ lotes) | ✓ |
| Importação GeoJSON de geometrias | ✓ |
| Cartografia Vila Cumbula — auditoria de planta (`/cartography/.../validate`) | ✓ |

### Qualidade

| Métrica | Valor (Jul 2026) |
|---------|------------------|
| Testes backend (`pytest`) | ~121 |
| Testes frontend (`vitest`) | 93 |
| E2E seguro (`run_e2e_safe.py`) | ✓ |
| Build frontend (`npm run build`) | ✓ |

---

## Arquitectura

### Visão geral

```text
┌─────────────────┐     JWT      ┌─────────────────┐    asyncpg    ┌─────────────────┐
│  React (Vite)   │ ──────────▶  │  FastAPI        │ ────────────▶ │  PostgreSQL 16  │
│  frontend/      │   REST       │  backend/       │   SQLAlchemy  │                 │
└─────────────────┘              └─────────────────┘               └─────────────────┘
```

### Stack

| Camada | Tecnologias |
|--------|-------------|
| Frontend | React 19, Vite, TailwindCSS, shadcn/ui, React Query, React Router, Zod |
| Backend | Python 3.12+, FastAPI, SQLAlchemy 2 (async), Alembic, Pydantic |
| Base de dados | PostgreSQL 16, JSONB (coordenadas GIS, contexto workflow) |
| Infraestrutura | Docker, Docker Compose, Nginx (frontend prod) |

### Módulos backend (`app/modules/`)

| Módulo | Responsabilidade |
|--------|------------------|
| `crm/` | Leads, pipeline, agenda, contactos |
| `workflow/` | Workflow Engine + processo `sale_lot` |
| `sales/` | Vendas, contratos, pagamentos (facade comercial) |
| `reservations/` | Reservas formais de lotes |
| `contracts/` | Gestão de contratos |
| `receipts/` | Recibos |
| `finance/` | Motor financeiro, recebíveis, dashboard |
| `documentation/` | Documentos pós-contrato |
| `post_sale/` | Serviços pós-venda |
| `gis/` | Mapa operacional, dossiê, pesquisa, import GeoJSON |
| `data_import/` | Importação Excel de lotes |

### Padrão arquitectural

- **Legado:** `app/api/v1/` + `app/services/` — CRUD base (empreendimentos, clientes, lotes, dashboard).
- **Modular:** cada módulo com `api/`, `services/`, `schemas/`, `constants.py`.
- **Workflow:** Clean Architecture — `domain/` → `application/` → `infrastructure/` + `definitions/` + `integrations/`.
- **Frontend GIS:** `InteractiveDevelopmentMap` → `MapCanvas` + `LotMapSidePanel` + serviços `gisService`.
- **Sincronização:** alterações de workflow invalidam queries `['gis']`, `['lots']`, `['sales']`, `['finance']`.

### API principal (prefixo `/api/v1`)

| Prefixo | Domínio |
|---------|---------|
| `/auth`, `/users`, `/roles` | Identidade |
| `/developments`, `/clients`, `/lots` | Imobiliário |
| `/crm/*` | CRM |
| `/workflow/*` | Workflow Engine |
| `/sales/*` | Vendas |
| `/reservations/*` | Reservas |
| `/contracts/*` | Contratos |
| `/receipts/*` | Recibos |
| `/finance/*` | Financeiro |
| `/gis/*` | Mapa e dossiê |
| `/documentation/*` | Documentos |
| `/post-sale/*` | Pós-venda |

Documentação complementar: [`ARCHITECTURE.md`](./ARCHITECTURE.md), [`DATABASE.md`](./DATABASE.md), [`API_STANDARDS.md`](./API_STANDARDS.md).

---

## Workflow oficial — `sale_lot`

Processo **único e homologado** para venda de lote. Definição: `backend/app/modules/workflow/definitions/sale_lot.py`.

### Fluxo principal

```text
Lead
  → Visita Agendada
  → Visita Realizada
  → Qualificado
  → Reserva
  → Entrada
  → Contrato
  → Plano de Pagamentos
  → Pagamentos
  → Quitação
  → Entrega do Lote
  → Documentação
  → Concluído
```

### Cancelamento

De qualquer estado não terminal → **Cancelado** (observações obrigatórias, permissão `workflow.sales.cancel`).

### Caminhos de pagamento

| Caminho | Descrição |
|---------|-----------|
| **À vista** | Após contrato, quitação directa; estados financeiros condensados |
| **Parcelado** | Plano de 1–6 prestações; avanço condicionado a pagamentos registados |

### Guards (pré-transição)

| Guard | Regra |
|-------|-------|
| `SaleLotCancelGuard` | Observações obrigatórias ao cancelar |
| `SaleLotRequireLotGuard` | Lote associado antes de reserva |
| `SaleLotClientGuard` | Cliente associado (conversão automática de lead) |
| `SaleLotLotAvailabilityGuard` | Lote disponível; sem conflito com outro fluxo activo |
| Guards financeiros | Entrada paga, contrato assinado, quitação total |

### Effects (pós-transição)

| Effect | Acção |
|--------|-------|
| `SaleLotTerminalTimestampsEffect` | `completed_at` / `cancelled_at` |
| `SaleLotLotSyncEffect` | Actualiza `lots.status` no mapa e CRUD |
| `SaleLotLeadSyncEffect` | Actualiza `leads.status` no CRM |

### Mapeamento lote ↔ workflow

| Estado workflow | Estado lote |
|-----------------|-------------|
| `reservation` | `reserved` |
| `entrada_recebida`, `contract_signed`, `payment_plan`, `in_payment` | `in_payment` |
| `paid_off`, `lot_delivered`, `documentation`, `completed` | `sold` |
| `cancelled` (se reservado/em pagamento) | `available` |

### Permissões financeiras

Estados que exigem `workflow.sales.transition.financial`:

- `entrada_recebida`, `contract_signed`, `payment_plan`, `in_payment`, `paid_off`

Documentação completa: [`WORKFLOWS.md`](./WORKFLOWS.md), [`BUSINESS_RULES.md`](./BUSINESS_RULES.md).

---

## Limitações conhecidas

| # | Limitação | Impacto | Mitigação Beta |
|---|-----------|---------|----------------|
| L1 | **Geometrias Vila Cumbula** — import `--apply` pendente na base operacional | Mapa mostra lotes sem polígonos até importação | Executar `import_geometries_to_erp.py --apply` ou import UI GeoJSON |
| L2 | **Workflow definitions em código** | Novos processos exigem deploy | Aceitável para Beta; evolução planeado em Q3/Q4 |
| L3 | **Sem CI/CD automatizado** | Regressões dependem de execução manual de testes | Checklist de release obrigatório |
| L4 | **Auditoria parcial** | Nem todos os CRUDs escrevem `audit_logs` | Workflow e transições financeiras auditados |
| L5 | **Parsers SVG/DXF** | Apenas stubs; GeoJSON é o formato suportado | Usar pipeline cartográfico GeoJSON |
| L6 | **Concorrência workflow** | Duas transições simultâneas podem competir | Evitar operações paralelas no mesmo negócio |
| L7 | **Histórico de preços** | RN-LOT-03 parcialmente implementada | Alteração de preço sem histórico dedicado |
| L8 | **Multas por atraso** | RN-PAG-03 não automatizada | Controlo manual de cobrança |
| L9 | **Portal do cliente** | Não implementado | Consulta apenas via utilizadores internos |
| L10 | **Notificações assíncronas** | Stub no event dispatcher | Sem e-mail/SMS automático |
| L11 | **Monitorização** | Sem APM/logs estruturados centralizados | Logs de aplicação locais |
| L12 | **Catálogo cartográfico vs ERP** | 759 lotes catalogados separados de `lot_id` até bridge | Script de importação documentado |

---

## Bugs conhecidos

| # | Bug | Severidade | Estado | Notas |
|---|-----|------------|--------|-------|
| B1 | Documentação desactualizada em ficheiros legados (`ROADMAP.md`, `release-0.2.md`, `architecture-report.md`) | Baixa | Documentado | Referir este documento como fonte de verdade Beta |
| B2 | Aviso `passlib` / `crypt` deprecated (Python 3.13) | Baixa | Conhecido | Sem impacto em Python 3.12 |
| B3 | Chunk JS principal > 500 kB (Vite warning) | Baixa | Conhecido | Performance aceitável; code-split futuro |
| B4 | Sincronização lead↔workflow incompleta em estados intermédios | Média | Monitorizar | Ver `workflow-report.md` §7.3 |
| B5 | `FEATURE-001-Venda-Lote.md` marca estado "Proposta" — desactualizado | Baixa | Documentado | Módulo comercial está concluído e homologado |

**Bugs críticos abertos:** nenhum identificado na suíte de testes completa (Jul 2026).

---

## Roadmap pós-Beta

Prioridades sugeridas **sem compromisso de datas**. Detalhe em [`ROADMAP.md`](./ROADMAP.md).

### Q3 2026 — Estabilização e operação

| Entrega | Prioridade |
|---------|:----------:|
| Import geometrias Vila Cumbula em produção | Alta |
| CI/CD (pytest + vitest + build) | Alta |
| Activar auditoria em todos os CRUDs | Média |
| Histórico de preços de lote (RN-LOT-03) | Média |
| Alertas de reserva (15 dias) | Média |

### Q4 2026 — Expansão

| Entrega | Prioridade |
|---------|:----------:|
| Multas e cobrança automatizada | Média |
| Caixa (abertura/fecho) | Média |
| Portal do cliente | Média |
| Relatórios executivos | Média |
| Workflow definitions persistidas em BD | Baixa |

### 2027 — Processos transversais

| Entrega | Prioridade |
|---------|:----------:|
| Processos: DUAT autónomo, titularidade, arrendamento | Planeado |
| Sub-workflows e tarefas paralelas | Planeado |
| Notificações assíncronas (e-mail/SMS) | Planeado |

---

## Instalação e verificação Beta

### Pré-requisitos

- Docker + Docker Compose
- Node.js 20+ (desenvolvimento frontend)
- Python 3.12+ (desenvolvimento backend)

### Arranque

```bash
docker compose up -d
cd backend && .venv/bin/alembic upgrade head
cd backend && PYTHONPATH=. python -m app.scripts.seed_rbac
cd backend && PYTHONPATH=. python -m app.scripts.seed_demo
```

### Verificação de release

```bash
# Backend
cd backend && .venv/bin/pytest -q

# Frontend
cd frontend && npm test -- --run && npm run build

# E2E seguro (opcional, requer PostgreSQL local)
cd backend && PYTHONPATH=. python scripts/run_e2e_safe.py
```

---

## Documentação relacionada

| Documento | Conteúdo |
|-----------|----------|
| [`BUSINESS_RULES.md`](./BUSINESS_RULES.md) | Regras de negócio oficiais |
| [`WORKFLOWS.md`](./WORKFLOWS.md) | Detalhe técnico do workflow |
| [`features/FEATURE-001-Venda-Lote.md`](./features/FEATURE-001-Venda-Lote.md) | Especificação histórica da venda |
| [`backend/docs/E2E_TESTING.md`](../backend/docs/E2E_TESTING.md) | Testes E2E seguros |
| [`CHANGELOG.md`](./CHANGELOG.md) | Histórico de alterações |
| [`ROADMAP.md`](./ROADMAP.md) | Roadmap detalhado |

---

## Confirmação de release

| Critério | Estado |
|----------|:------:|
| Módulo comercial funcional e homologado | ✓ |
| Testes backend a passar | ✓ |
| Testes frontend a passar | ✓ |
| Build de produção frontend | ✓ |
| Mapa como interface operacional oficial | ✓ |
| Política de regressão documentada | ✓ |
| Sem bugs críticos abertos | ✓ |

**Veredicto:** A versão **1.0.0-beta** está apta para **homologação interna contínua** e operação piloto em Vila Cumbula. Não está certificada para produção comercial plena até conclusão de CI/CD, import cartográfico operacional e validação de carga em ambiente espelho.

---

*FGLC Grupo — ERP Imobiliário · Documento gerado pelo Release Manager · Julho 2026*
