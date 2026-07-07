# Relatório — FEATURE-001 Venda Completa de Lote

| Campo | Valor |
|-------|-------|
| Feature | FEATURE-001 — Venda Completa de Lote |
| Data | Julho 2026 |
| Estado | ✓ Concluída |
| Especificação | `docs/features/FEATURE-001-Venda-Lote.md` |

---

## 1. Resumo executivo

A FEATURE-001 completa o ciclo de **venda de lote** no FGLC ERP, integrando o Workflow Engine existente com **contratos**, **pagamentos** e **recibos**. A equipa comercial pode agora executar uma venda de ponta a ponta através da interface dedicada em `/sales`, com validação automática de regras de negócio em cada transição de workflow.

---

## 2. Entregas

### 2.1 Backend

| Componente | Ficheiro(s) | Descrição |
|------------|-------------|-----------|
| Migration 009 | `alembic/versions/009_feature_001_sale_contract_link.py` | Liga contrato ↔ workflow |
| Módulo Sales | `app/modules/sales/` | Serviços, schemas, API |
| ContractService | `services/contract_service.py` | Criação de contrato e plano de pagamentos |
| PaymentService | `services/payment_service.py` | Registo de pagamento + recibo |
| SaleService | `services/sale_service.py` | Listagem e detalhe enriquecido |
| SaleFinanceHelper | `services/finance_helper.py` | Utilitários financeiros partilhados |
| API Router | `api/router.py` | 7 endpoints em `/api/v1/sales` |
| Guards (4 novos) | `integrations/sale_lot.py` | Entrada, contrato, quitação |
| Effect (1 novo) | `SaleLotContractLifecycleEffect` | Ciclo de vida do contrato |

### 2.2 Frontend

| Componente | Ficheiro(s) | Descrição |
|------------|-------------|-----------|
| SalesPage | `pages/sales/SalesPage.tsx` | Lista de vendas |
| SaleDetailPage | `pages/sales/SaleDetailPage.tsx` | Detalhe completo |
| SaleProgressStepper | `components/sales/SaleProgressStepper.tsx` | Barra de progresso |
| SaleContractForm | `components/sales/SaleContractForm.tsx` | Criação de contrato |
| SaleContractCard | `components/sales/SaleContractCard.tsx` | Resumo do contrato |
| SalePaymentList | `components/sales/SalePaymentList.tsx` | Lista de prestações |
| SalePaymentDialog | `components/sales/SalePaymentDialog.tsx` | Registo de pagamento |
| SaleFinancialSummary | `components/sales/SaleFinancialSummary.tsx` | Totais financeiros |
| salesService | `services/sales.ts` | Cliente HTTP |
| Tipos | `types/sales.ts` | TypeScript |
| Utilitários | `lib/sale-utils.ts` | Formatação e lógica de UI |
| Rotas | `App.tsx` | `/sales`, `/sales/:id` |
| Navegação | `navigation.ts` | Item "Vendas" no menu |

### 2.3 Documentação

| Documento | Descrição |
|-----------|-----------|
| `docs/features/FEATURE-001-Venda-Lote.md` | Especificação completa |
| `docs/MASTER_PLAN.md` | Plano mestre (criado) |
| `docs/ROADMAP.md` | Actualizado (Fase 2.1 + Fase 3 parcial) |
| `docs/CHANGELOG.md` | Entrada FEATURE-001 |
| `docs/reports/feature-001.md` | Este relatório |

### 2.4 Testes

| Ficheiro | Cobertura |
|----------|-----------|
| `tests/test_sale_contract_service.py` | Plano de pagamentos, quitação |
| `tests/test_sale_guards.py` | Máquina de estados + cancelamento |
| `src/lib/sale-utils.test.ts` | Utilitários frontend |

---

## 3. APIs implementadas

| Método | Endpoint | Permissão |
|--------|----------|-----------|
| GET | `/api/v1/sales` | `workflow.sales.view` |
| GET | `/api/v1/sales/{workflow_id}` | `workflow.sales.view` |
| POST | `/api/v1/sales/{workflow_id}/contract` | `contracts.create` |
| GET | `/api/v1/sales/{workflow_id}/contract` | `contracts.view` |
| GET | `/api/v1/sales/contracts/{id}/payments` | `payments.view` |
| GET | `/api/v1/sales/contracts/{id}/summary` | `contracts.view` |
| POST | `/api/v1/sales/contracts/{id}/payments/{pid}/pay` | `payments.create` |

---

## 4. Regras de negócio implementadas

| Regra | Implementação | Estado |
|-------|---------------|--------|
| Modalidades à vista e parcelada | `ContractCreate.sale_modality` | ✓ |
| Máx. 6 prestações | Validação em `ContractService` | ✓ |
| Entrada obrigatória em parcelado | Validação + guard | ✓ |
| Número contrato `CT-{ano}-{seq}` | `SaleFinanceHelper.next_contract_number` | ✓ |
| Número recibo `RC-{ano}-{seq}` | `SaleFinanceHelper.next_receipt_number` | ✓ |
| Recibo por pagamento | `PaymentService.register_payment` | ✓ |
| Entrada paga antes de `entrada_recebida` | `SaleLotDownPaymentGuard` | ✓ |
| Contrato antes de `entrada_recebida` | `SaleLotContractGuard` | ✓ |
| Quitação antes de `paid_off` | `SaleLotPaidOffGuard` | ✓ |
| Cancelamento cancela contrato | `SaleLotContractLifecycleEffect` | ✓ |
| Sync estado lote | `SaleLotLotSyncEffect` (existente) | ✓ |

---

## 5. Critérios de aceitação

| ID | Critério | Estado |
|----|----------|--------|
| AC-01 | Listar vendas em `/sales` | ✓ |
| AC-02 | Detalhe com workflow, contrato e pagamentos | ✓ |
| AC-03 | Contrato à vista ou parcelado | ✓ |
| AC-04 | Plano de pagamentos automático | ✓ |
| AC-05 | Recibo automático por pagamento | ✓ |
| AC-06 | Bloqueio `entrada_recebida` sem entrada paga | ✓ |
| AC-07 | Bloqueio `paid_off` sem quitação | ✓ |
| AC-08 | Cancelamento cancela contrato e prestações | ✓ |
| AC-09 | Sync estado do lote | ✓ |
| AC-10 | Permissões RBAC | ✓ |
| AC-11 | Testes automatizados | ✓ |

---

## 6. Fora de âmbito (conforme especificação)

- Multas por atraso (RN-PAG-03)
- Tabela `reservations` dedicada
- Upload de documentos
- Caixa (abertura/fecho)
- Portal do cliente
- Histórico de preços de lote

---

## 7. Limitações conhecidas

- Multas por atraso não implementadas; prestações em atraso não geram penalização automática.
- Sem upload de documentos; `document_ids` em transições requer IDs pré-existentes.
- Listagem de vendas sem filtros avançados por empreendimento (apenas pesquisa textual).
- Auditoria global (`audit_logs`) não activa nos novos endpoints de contrato/pagamento.
- `WorkflowApplicationService` mantém acoplamento residual a `sale_lot` (pré-existente).

---

## 8. Fluxo de utilização

```text
1. Lead criado → workflow inicia automaticamente
2. Pipeline CRM → avançar até Reserva
3. Associar lote no painel de workflow
4. Abrir /sales → seleccionar venda
5. Criar contrato (à vista ou parcelado)
6. Registar pagamento da entrada
7. Avançar workflow → Entrada Recebida → Contrato Assinado → Em Pagamento
8. Registar prestações restantes
9. Avançar → Quitado → Lote Entregue → DUAT → Concluído
```

---

## 9. Ficheiros criados/modificados

### Criados (28 ficheiros)

```text
backend/alembic/versions/009_feature_001_sale_contract_link.py
backend/app/modules/sales/ (módulo completo)
backend/tests/test_sale_contract_service.py
backend/tests/test_sale_guards.py
docs/features/FEATURE-001-Venda-Lote.md
docs/MASTER_PLAN.md
docs/reports/feature-001.md
frontend/src/pages/sales/ (2 páginas)
frontend/src/components/sales/ (7 componentes)
frontend/src/services/sales.ts
frontend/src/types/sales.ts
frontend/src/lib/sale-utils.ts
frontend/src/lib/sale-utils.test.ts
```

### Modificados (12 ficheiros)

```text
backend/app/models/real_estate.py
backend/app/models/workflow.py
backend/app/api/v1/router.py
backend/app/modules/workflow/integrations/sale_lot.py
backend/app/modules/workflow/definitions/sale_lot.py
frontend/src/App.tsx
frontend/src/config/navigation.ts
frontend/src/types/auth.ts
docs/ROADMAP.md
docs/CHANGELOG.md
```

---

## 10. Conclusão

A FEATURE-001 entrega a **venda completa de lote** como processo integrado no FGLC ERP. O workflow comercial, os contratos e os pagamentos funcionam como um fluxo único com validações automáticas, interface dedicada e base para evolução do módulo financeiro (multas, caixa, KPIs).

**Próximo passo recomendado:** FEATURE-002 — Reservas formais com alertas de 15 dias.

---

*Relatório gerado após implementação da FEATURE-001 — FGLC ERP.*
