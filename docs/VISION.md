# Visão — FGLC ERP

> **Canonical:** [`docs/00_PROJECT_VISION.md`](./00_PROJECT_VISION.md) — project vision and RC1 priority.

| Campo | Valor |
|-------|-------|
| Produto | FGLC ERP |
| Empresa | FGLC Grupo |
| Primeiro empreendimento | Vila Cumbula |
| Moeda | Metical (Mt) |
| Versão do documento | 1.0 |
| Última atualização | Julho 2026 |

---

## Propósito

O **FGLC ERP** é o sistema central de gestão imobiliária da FGLC Grupo. O objectivo é digitalizar a operação de empreendimentos: cadastro de lotes e clientes, acompanhamento comercial, controlo do ciclo de venda e, numa fase posterior, contratos, pagamentos e documentação.

O primeiro empreendimento de referência é a **Vila Cumbula**, com arquitectura preparada para suportar múltiplos empreendimentos.

---

## Estado actual do produto

### O que já existe

| Área | Capacidades implementadas |
|------|---------------------------|
| **Identidade** | Autenticação JWT, perfis RBAC, gestão de utilizadores |
| **Imobiliário** | CRUD de empreendimentos, clientes e lotes |
| **CRM** | Leads, pipeline Kanban, agenda, contactos, follow-ups, lembretes, conversão lead→cliente |
| **Workflow** | Motor genérico com processo `sale_lot` (venda de lote), histórico, auditoria e eventos |
| **Dashboard** | Contagens operacionais (empreendimentos, clientes, lotes, utilizadores) |
| **Interface** | Design System, layout com sidebar/navbar, rotas protegidas por permissão |

### Stack tecnológica

| Camada | Tecnologias |
|--------|-------------|
| Frontend | React 19, Vite, TailwindCSS, shadcn/ui, React Query, React Router, Axios, Zod |
| Backend | Python 3.12+, FastAPI, SQLAlchemy 2 (async), Alembic, Pydantic |
| Base de dados | PostgreSQL 16 |
| Infraestrutura | Docker, Docker Compose |

---

## Princípios adoptados

1. **Dados reais** — sem mocks em produção; dashboard e listagens usam dados da API.
2. **Multi-empreendimento** — empreendimentos e lotes são entidades de primeiro nível.
3. **Modularidade** — módulos CRM e Workflow em `backend/app/modules/`.
4. **Rastreabilidade** — transições de workflow registadas com utilizador, data, observações e auditoria.
5. **RBAC** — acesso controlado por perfil e permissões granulares.

---

## Perfis de utilizador (implementados)

| Perfil | Código | Uso actual |
|--------|--------|------------|
| Administrador | `administrador` | Acesso total |
| Gerente | `gerente` | Supervisão operacional e comercial |
| Comercial | `comercial` | CRM, clientes, lotes, workflow comercial |
| Caixa | `caixa` | Permissões financeiras no workflow; sem módulo financeiro activo |

---

## Planned

- Portal do Cliente (consulta de contratos, pagamentos e documentos).
- Módulo financeiro completo (contratos, pagamentos, recibos, caixa).
- Reservas formais com alertas e histórico de preços.
- GIS / mapa de lotes.
- Upload e gestão documental.
- Relatórios executivos e KPIs financeiros.
- Notificações assíncronas a partir do `workflow_event_log`.
- Integração com ecossistema **FGLC Platform** (API pública, mobile, portais).
