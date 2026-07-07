# Release 0.1 — MVP Operacional

**Estado:** Concluída  
**Data:** 2026-07-02  
**Objectivo:** Permitir vender um lote real do início ao fim.

## Resumo

A Release 0.1 entrega o fluxo operacional mínimo de venda de lote, com nove features integradas: Lead, Cliente, Negócio (Deal), Reserva, Contrato, Entrada, Recibo, Workflow e Dashboard. Cada feature inclui API, interface, auditoria e testes.

## Fluxo operacional (happy path)

```
Lead → Qualificação → Visita → Reserva → Entrada → Contrato → Pagamentos → Quitado → Concluído
```

## Features

| # | Feature | Estado | API | UI | Auditoria | Testes | Documentação |
|---|---------|--------|-----|----|-----------|--------|--------------|
| 1 | Lead | ✅ | `GET/POST/PATCH/DELETE /api/v1/crm/leads` | `/crm/leads`, `/crm/pipeline` | `lead.create/update/delete/convert` | `test_release_lead.py` | [01-lead.md](../release-0.1/01-lead.md) |
| 2 | Cliente | ✅ | `GET/POST/PATCH/DELETE /api/v1/clients` | `/clients` | `client.create/update/delete` | `test_release_client.py` | [02-cliente.md](../release-0.1/02-cliente.md) |
| 3 | Deal (Negócio) | ✅ | `GET /api/v1/deals`, `GET /api/v1/sales` | `/sales`, `/deals` | via workflow | `test_release_deal.py` | [03-deal.md](../release-0.1/03-deal.md) |
| 4 | Reserva de Lote | ✅ | `GET/POST /api/v1/reservations`, `POST .../cancel` | `/reservations`, botão no negócio | `reservation.create/cancel` | `test_reservation_service.py` | [04-reserva.md](../release-0.1/04-reserva.md) |
| 5 | Contrato | ✅ | `POST/GET /api/v1/sales/{id}/contract` | `SaleContractForm` | `contract.create` | `test_sale_contract_service.py` | [05-contrato.md](../release-0.1/05-contrato.md) |
| 6 | Entrada | ✅ | `POST .../payments/{id}/pay` (prestação #0) | `SalePaymentDialog` | `payment.pay` | `test_release_entrada.py` | [06-entrada.md](../release-0.1/06-entrada.md) |
| 7 | Recibo | ✅ | `GET /api/v1/receipts` | `/receipts` | `receipt.issue` | `test_release_receipt.py` | [07-recibo.md](../release-0.1/07-recibo.md) |
| 8 | Workflow | ✅ | `/api/v1/workflow/sales` | `WorkflowPanel` | `workflow.transition` | `test_release_workflow.py`, `test_sale_guards.py` | [08-workflow.md](../release-0.1/08-workflow.md) |
| 9 | Dashboard | ✅ | `GET /api/v1/dashboard/stats` | `/dashboard` | N/A | `test_release_dashboard.py` | [09-dashboard.md](../release-0.1/09-dashboard.md) |

## Infraestrutura transversal

| Componente | Descrição |
|------------|-----------|
| `AuditService` | Registo centralizado em `audit_logs` |
| `GET /api/v1/audit` | Consulta de logs (permissão `audit.view`) |
| Migration `010` | Tabela `reservations` |
| Permissões novas | `deals.view`, `reservations.*` |

## Migração

```bash
cd backend && alembic upgrade head
python -m app.scripts.seed_rbac  # novas permissões
```

## Testes

```bash
cd backend && pytest tests/ -q
cd frontend && npm run test
```

## Fora de escopo (Release 0.1)

- Portal do cliente, GIS avançado, PDF de contrato, cobrança automática, relatórios analíticos, portal DUAT.

## Histórico de entrega

| Data | Feature | Notas |
|------|---------|-------|
| 2026-07-02 | Infra auditoria | `AuditService`, API `/audit` |
| 2026-07-02 | Lead | Auditoria em CRUD e conversão |
| 2026-07-02 | Cliente | Auditoria em CRUD |
| 2026-07-02 | Deal | API `/deals`, UI renomeada para Negócios |
| 2026-07-02 | Reserva | Módulo completo + migration 010 |
| 2026-07-02 | Contrato | Auditoria na criação |
| 2026-07-02 | Entrada | Auditoria no pagamento da prestação #0 |
| 2026-07-02 | Recibo | API listagem + página `/receipts` |
| 2026-07-02 | Workflow | Testes de path MVP |
| 2026-07-02 | Dashboard | Métricas comerciais e financeiras |

---

## Release 0.1.1 — Importação de Dados Reais

**Estado:** Concluída  
**Objectivo:** Preparar importação dos 759 lotes reais da Vila Cumbula.

| Componente | Estado | Detalhes |
|------------|--------|----------|
| Módulo Data Import | ✅ | `backend/app/modules/data_import/` |
| UI Wizard (7 passos) | ✅ | `/admin/import` |
| Importação Lotes | ✅ | 8 campos, validações completas |
| Modelo Excel | ✅ | Download sem dados fictícios |
| Exportação Excel | ✅ | Por empreendimento |
| Auditoria | ✅ | `data_import.lots` |
| Testes | ✅ | `test_lot_import_mapper.py`, `test_lot_import_validator.py` |
| Documentação | ✅ | [data-import.md](../release-0.1.1/data-import.md) |

```bash
pip install openpyxl==3.1.5
python -m app.scripts.seed_rbac  # data_import.view, data_import.execute
```
