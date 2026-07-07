# Master Plan — FGLC ERP

Plano mestre de desenvolvimento do FGLC ERP. Actualizado conforme entregas concluídas.

| Campo | Valor |
|-------|-------|
| Produto | FGLC ERP |
| Empresa | FGLC Grupo |
| Empreendimento piloto | Vila Cumbula |
| Última actualização | Julho 2026 |

---

## 1. Visão

ERP imobiliário orientado por processos de negócio, com Workflow Engine como componente central para controlar ciclos operacionais (venda, DUAT, titularidade, etc.).

---

## 2. Fases de desenvolvimento

| Fase | Nome | Estado | Entregas principais |
|------|------|--------|---------------------|
| 0 | Fundação técnica | ✓ Concluída | Docker, JWT, RBAC, Design System |
| 1 | Operação imobiliária base | ◐ Parcial | CRUD empreendimentos, clientes, lotes |
| 2 | CRM e workflow comercial | ◐ Parcial | Leads, pipeline, workflow `sale_lot` |
| **2.1** | **FEATURE-001 Venda Completa** | **✓ Concluída** | **Contratos, pagamentos, recibos, UI vendas** |
| 3 | Financeiro avançado | — Planeada | Multas, caixa, KPIs |
| 4 | Documentos e despesas | — Planeada | Upload, anexos obrigatórios |
| 5 | GIS / Mapa | **✓ Concluída** | Mapa vectorial, dossiê digital, pesquisa |
| 6 | Portal do cliente | — Planeada | Autenticação e consulta |

---

## 3. Features

| ID | Nome | Estado | Documento |
|----|------|--------|-----------|
| FEATURE-001 | Venda Completa de Lote | ✓ Concluída | `docs/features/FEATURE-001-Venda-Lote.md` |
| FEATURE-002 | Reservas formais | — Planeada | — |
| FEATURE-003 | Módulo financeiro avançado | — Planeada | — |
| FEATURE-004 | Gestão documental | — Planeada | — |
| FEATURE-005 | DUAT (processo autónomo) | — Planeada | — |
| **Release 0.2** | **GIS Imobiliário** | **✓ Concluída** | `docs/reports/release-0.2.md` |

---

## 4. Arquitectura alvo

```text
┌─────────────────────────────────────────────────────────┐
│                    Frontend (React)                      │
│  CRM │ Vendas │ Lotes │ GIS Mapa │ Clientes │ Dashboard │ Admin    │
└────────────────────────┬────────────────────────────────┘
                         │ REST API
┌────────────────────────▼────────────────────────────────┐
│                   Backend (FastAPI)                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────────────────┐ │
│  │   CRM    │  │  Sales   │  │  Workflow Engine     │ │
│  │  module  │  │  module  │  │  (kernel genérico)   │ │
│  └──────────┘  └──────────┘  └──────────────────────┘ │
│  ┌──────────┐  ┌──────────┐  ┌──────────────────────┐ │
│  │   GIS    │  │ Identity │  │  Finance (planned)   │ │
│  └──────────┘  └──────────┘  └──────────────────────┘ │
└────────────────────────┬────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────┐
│                   PostgreSQL 16                           │
└─────────────────────────────────────────────────────────┘
```

---

## 5. Prioridades imediatas

1. Estabilizar Workflow Engine (desacoplar kernel de `sale_lot`).
2. FEATURE-002 — Reservas formais com alertas de 15 dias.
3. Expandir cobertura de testes automatizados.
4. Auditoria activa em todos os CRUDs.
5. Seed Vila Cumbula.

---

## 6. Documentação

| Documento | Descrição |
|-----------|-----------|
| `docs/VISION.md` | Visão do produto |
| `docs/PRD.md` | Requisitos implementados |
| `docs/ARCHITECTURE.md` | Arquitectura técnica |
| `docs/BUSINESS_RULES.md` | Regras de negócio oficiais |
| `docs/ROADMAP.md` | Roadmap detalhado |
| `docs/features/` | Especificações de features |
| `docs/reports/` | Relatórios técnicos e de auditoria |

---

## 7. Qualidade

| Ferramenta | Backend | Frontend |
|------------|---------|----------|
| Lint | Ruff | ESLint |
| Formatação | Black | Prettier |
| Tipagem | mypy | TypeScript strict |
| Testes | pytest | Vitest |
| Git Hooks | pre-commit | pre-commit |

---

*Plano mestre FGLC ERP — FGLC Grupo.*
