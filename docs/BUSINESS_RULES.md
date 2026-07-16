# Regras de Negócio — FGLC ERP

> **Canonical:** [`docs/02_BUSINESS_RULES.md`](./02_BUSINESS_RULES.md) — permanent rules + invariant engine.

**Documento oficial de regras de negócio**

| Campo | Valor |
|-------|-------|
| Produto | FGLC ERP |
| Empresa | FGLC Grupo |
| Versão | 1.0 |
| Moeda | Metical (Mt) |
| Primeiro empreendimento | Vila Cumbula |

---

## 1. Empreendimentos

### RN-EMP-01 — Primeiro empreendimento

O primeiro empreendimento a ser gerido pelo sistema é a **Vila Cumbula**. Todos os fluxos iniciais de validação, testes e operação devem ser executados com este empreendimento.

### RN-EMP-02 — Multi-empreendimento

O sistema deve suportar **vários empreendimentos** simultaneamente. Cada empreendimento é independente em termos de lotes, reservas e relatórios, mas partilha a mesma base de clientes e utilizadores.

### RN-EMP-03 — Código único

Cada empreendimento deve ter um **código único** no sistema. Códigos duplicados são rejeitados.

### RN-EMP-04 — Eliminação

Um empreendimento com lotes associados **não pode ser eliminado**. Apenas soft delete quando não houver dependências.

### RN-EMP-05 — Estados

Estados válidos: `planning` (planeamento), `selling` (comercialização), `completed` (concluído), `cancelled` (cancelado).

---

## 2. Lotes

### RN-LOT-01 — Unicidade

O número do lote deve ser **único** dentro da combinação `empreendimento + quadra + número`. Duplicatas são rejeitadas.

### RN-LOT-02 — Campos obrigatórios

Todo lote deve ter: empreendimento, número, área (m²), tipo, preço (Mt) e estado.

### RN-LOT-03 — Alteração de preço

**Apenas o perfil Administrador** pode alterar o preço de um lote. Qualquer alteração de preço deve:

1. Ser registada no **histórico de preços** do lote.
2. Gerar entrada de **auditoria** com valor anterior e novo.
3. Não afetar contratos já assinados (preço contratual é fixado no momento da venda).

### RN-LOT-04 — Estados do lote

| Estado | Código | Descrição |
|--------|--------|-----------|
| Disponível | `available` | Livre para reserva ou venda |
| Reservado | `reserved` | Bloqueado por reserva ativa |
| Em pagamento | `in_payment` | Contrato ativo, pagamento em curso |
| Vendido | `sold` | Quitação total concluída |
| Bloqueado | `blocked` | Indisponível por decisão administrativa |

### RN-LOT-05 — Transições de estado

```text
Disponível ──► Reservado ──► Em pagamento ──► Vendido
     ▲              │              │
     │              │              │
     └──────────────┘              │
     (cancelamento)                │
                                   │
     Disponível ◄──────────────────┘
     (cancelamento de contrato, com autorização)
```

Regras:

- **Disponível → Reservado**: ao criar reserva.
- **Reservado → Em pagamento**: ao criar contrato a partir da reserva.
- **Disponível → Em pagamento**: ao criar contrato direto (sem reserva prévia).
- **Em pagamento → Vendido**: **apenas após quitação total** do contrato (RN-LOT-07).
- **Reservado → Disponível**: ao cancelar ou expirar reserva.
- **Qualquer → Bloqueado**: apenas por Administrador ou Gerente.
- **Bloqueado → Disponível**: apenas por Administrador.

### RN-LOT-06 — Lote vendido é imutável

Um lote no estado **Vendido** não pode voltar a Disponível sem processo administrativo autorizado (Administrador) com registo de auditoria.

### RN-LOT-07 — Vendido apenas após quitação total

O lote **só passa ao estado Vendido** quando o contrato associado estiver **integralmente quitado** (soma de pagamentos = valor total do contrato, incluindo multas). Contrato assinado ou em pagamento parcial mantém o lote em **Em pagamento**.

### RN-LOT-08 — Histórico

Toda alteração relevante de lote (estado, preço, dados cadastrais) deve ser registada no **histórico do lote** com data, utilizador e valores anterior/novo.

---

## 3. Clientes

### RN-CLI-01 — Número único

Cada cliente deve ter um **número de cliente único** no sistema.

### RN-CLI-02 — Múltiplos lotes

Um cliente pode comprar **vários lotes**, no mesmo ou em empreendimentos diferentes. Cada lote gera um contrato independente.

### RN-CLI-03 — Dados obrigatórios

Nome completo e número de cliente são obrigatórios. Documento de identificação, telefone e email são fortemente recomendados.

### RN-CLI-04 — Soft delete

Clientes eliminados são preservados por soft delete. Contratos e pagamentos associados permanecem consultáveis.

### RN-CLI-05 — Cliente global

A tabela de clientes é **global** (não por empreendimento). A associação a empreendimentos é feita via contratos e reservas.

---

## 4. Reservas

### RN-RES-01 — Bloqueio de lote

Uma **reserva bloqueia o lote**. Enquanto a reserva estiver ativa, o lote fica no estado **Reservado** e indisponível para outros clientes ou vendedores.

### RN-RES-02 — Pré-requisitos

Para criar reserva:

1. Lote deve estar no estado **Disponível**.
2. Cliente deve estar registado e ativo.
3. Utilizador deve ter permissão de criar reservas.

### RN-RES-03 — Dados da reserva

Reserva deve conter: cliente, lote, data de criação, vendedor responsável, prazo de validade (opcional) e notas.

### RN-RES-04 — Alerta a cada 15 dias

O sistema deve gerar **alerta automático a cada 15 dias** para reservas ainda ativas (não convertidas em contrato nem canceladas). O alerta é enviado ao vendedor responsável e visível no dashboard.

### RN-RES-05 — Conversão em contrato

Reserva pode ser convertida em contrato. Ao converter:

1. Estado do lote passa de **Reservado** para **Em pagamento**.
2. Reserva é encerrada com status `converted`.
3. Alertas periódicos cessam.

### RN-RES-06 — Cancelamento

Ao cancelar reserva:

1. Lote volta ao estado **Disponível**.
2. Reserva é encerrada com status `cancelled`.
3. Alertas periódicos cessam.
4. Operação é auditada.

### RN-RES-07 — Expiração

Se definido prazo de validade, reserva expirada liberta automaticamente o lote (mesmas regras de cancelamento).

---

## 5. Contratos e Vendas

### RN-CON-01 — Modalidades de venda

O sistema suporta três modalidades:

| Modalidade | Código | Descrição |
|------------|--------|-----------|
| À vista | `cash` | Pagamento integral no ato |
| Reserva | `reservation` | Bloqueio temporário do lote |
| Entrada + prestações | `installment` | Entrada inicial + parcelas mensais |

### RN-CON-02 — Pré-requisitos de contrato

Para criar contrato:

1. Lote deve estar **Disponível** ou **Reservado** (para o mesmo cliente).
2. Cliente deve estar ativo.
3. Valor do contrato = preço do lote no momento da venda (não o preço atual se já alterado).

### RN-CON-03 — Contrato à vista

- Pagamento integral no ato da assinatura.
- Gera 1 único pagamento com vencimento imediato.
- Após registo do pagamento, contrato é quitado e lote passa a **Vendido**.

### RN-CON-04 — Contrato com entrada + prestações

- Exige **entrada inicial** (valor > 0).
- Saldo remanescente é dividido em prestações mensais.
- **Prazo máximo de parcelamento: 6 meses.**
- **Sem prazo mínimo** (pode ser 1 prestação).
- Plano de prestações é gerado automaticamente pelo sistema.

### RN-CON-05 — Cálculo de prestações

```text
saldo = valor_total - entrada
numero_prestacoes = solicitado pelo utilizador (1 a 6)
valor_prestacao = saldo / numero_prestacoes (arredondamento na última)
```

A última prestação absorve diferenças de arredondamento.

### RN-CON-06 — Número de contrato único

Cada contrato deve ter um **número único** gerado pelo sistema.

### RN-CON-07 — Cancelamento

Cancelamento de contrato exige permissão de **Gerente** ou **Administrador**. Ao cancelar:

1. Pagamentos pendentes são cancelados.
2. Lote volta a **Disponível** (se não houver outros contratos).
3. Operação é auditada com justificação obrigatória.

### RN-CON-08 — Contrato assinado é imutável

Após assinatura, os valores contratuais (preço, entrada, prestações) **não podem ser alterados**. Correções exigem cancelamento e novo contrato.

---

## 6. Pagamentos

### RN-PAG-01 — Associação

Todo pagamento deve estar associado a um **contrato** e, quando aplicável, a uma **prestação** específica.

### RN-PAG-02 — Valor

- Valor pago deve ser > 0.
- Valor pago não pode exceder o saldo em dívida da prestação/contrato sem confirmação explícita.

### RN-PAG-03 — Multa por atraso

Quando uma prestação ultrapassa a data de vencimento sem pagamento:

- Aplica-se **multa de 15%** sobre o valor em atraso da prestação.
- Multa é calculada automaticamente pelo sistema.
- Multa deve ser paga juntamente com a prestação em atraso.
- Multa é registada como componente separado no pagamento.

```text
valor_total_atraso = valor_prestacao + (valor_prestacao × 0.15)
```

### RN-PAG-04 — Recibo obrigatório

Todo pagamento registado deve gerar um **recibo**. Recibo não pode ser emitido sem pagamento associado.

### RN-PAG-05 — Quitação

Contrato é considerado **quitado** quando:

```text
soma(pagamentos.amount_paid) >= contrato.total_amount + soma(multas)
```

Ao quitar, o lote passa a **Vendido** (RN-LOT-07).

### RN-PAG-06 — Estorno

Estorno de pagamento exige permissão de **Gerente** ou **Administrador** e gera auditoria com justificação.

---

## 7. Recibos

### RN-REC-01 — Numeração sequencial

Recibos devem ter **numeração sequencial única** no sistema.

### RN-REC-02 — Dados obrigatórios

Recibo deve conter: número, data de emissão, valor, cliente, contrato, método de pagamento e utilizador emissor.

### RN-REC-03 — Cancelamento

Cancelamento de recibo exige permissão elevada e gera auditoria. Recibo cancelado não pode ser reutilizado.

### RN-REC-04 — Geração PDF

Recibos devem poder ser gerados em PDF e associados como documento.

---

## 8. Documentos

### RN-DOC-01 — Gestão documental completa

O sistema deve suportar gestão documental completa: upload, associação, consulta, download e eliminação controlada.

### RN-DOC-02 — Associação única

Cada documento deve pertencer a **exatamente uma entidade**: empreendimento, cliente, lote, contrato, pagamento ou recibo.

### RN-DOC-03 — Tipos permitidos

Tipos de ficheiro permitidos: PDF, JPG, PNG, DOC, DOCX, XLS, XLSX. Tamanho máximo configurável (default: 10 MB).

### RN-DOC-04 — Armazenamento

Ficheiros são armazenados em `uploads/` organizados por entidade:

```text
uploads/
├── vila-cumbula/
├── contratos/
├── recibos/
└── clientes/
```

### RN-DOC-05 — Permissões

- Upload: conforme permissão do módulo associado.
- Download: conforme permissão de visualização da entidade.
- Eliminação: permissão elevada (Gerente/Admin).

### RN-DOC-06 — Portal do Cliente

Clientes podem consultar e fazer download dos seus documentos (contratos, recibos, identificação) através do Portal do Cliente.

---

## 9. Despesas de Urbanização

### RN-DES-01 — Associação a empreendimento

Toda despesa de urbanização deve estar associada a um **empreendimento**.

### RN-DES-02 — Dados obrigatórios

Despesa deve conter: descrição, valor (Mt), data, categoria e utilizador responsável.

### RN-DES-03 — Categorias

Categorias sugeridas: infraestrutura, licenciamento, serviços públicos, manutenção, materiais, mão de obra, outros.

### RN-DES-04 — Comprovativo

Despesa pode ter documento comprovativo associado (fatura, recibo de fornecedor).

### RN-DES-05 — Relatórios

Despesas alimentam relatórios de custos por empreendimento e impactam indicadores de rentabilidade.

### RN-DES-06 — Permissões

Registo de despesas: **Gerente** e **Caixa**. Consulta: **Gerente**, **Administrador** e **Caixa**.

---

## 10. Portal do Cliente

### RN-POR-01 — Autenticação separada

O Portal do Cliente tem autenticação própria, vinculada ao registo de cliente (email + palavra-passe ou código de acesso).

### RN-POR-02 — Acesso restrito

Cliente acede **apenas** aos seus dados: contratos, pagamentos, recibos, documentos e lotes adquiridos.

### RN-POR-03 — Funcionalidades

- Consultar contratos ativos e histórico.
- Consultar plano de pagamentos e saldo em dívida.
- Consultar pagamentos efetuados.
- Download de recibos e documentos.
- Visualizar estado dos lotes adquiridos.

### RN-POR-04 — Sem alteração de dados

Cliente **não pode alterar** dados cadastrais, contratos ou pagamentos pelo portal. Alterações são feitas pela equipa interna.

---

## 11. Utilizadores e Permissões

### RN-USR-01 — Perfil obrigatório

Todo utilizador interno deve ter um **perfil (role)** atribuído. Utilizadores sem perfil não podem iniciar sessão.

### RN-USR-02 — Permissões granulares

Acesso a módulos e ações controlado por permissões no formato `modulo.acao` (ex.: `lots.create`, `contracts.view`).

### RN-USR-03 — Auto-proteção

Utilizador **não pode eliminar nem desativar** a própria conta.

### RN-USR-04 — Política de palavra-passe

Mínimo 8 caracteres, com pelo menos: 1 maiúscula, 1 minúscula, 1 dígito.

### RN-USR-05 — Alteração de preços

Permissão exclusiva do perfil **Administrador** (`lots.update_price` ou equivalente).

---

## 12. Auditoria

### RN-AUD-01 — Auditoria de todas as operações

**Todas as operações** de escrita (criar, atualizar, eliminar) em qualquer entidade de negócio devem gerar registo de auditoria.

### RN-AUD-02 — Dados de auditoria

Cada registo deve conter:

| Campo | Descrição |
|-------|-----------|
| `user_id` | Utilizador que executou a ação |
| `action` | Tipo: `create`, `update`, `delete`, `login`, `logout`, etc. |
| `entity_name` | Nome da tabela/entidade |
| `entity_id` | ID do registo afetado |
| `old_values` | Valores anteriores (JSON) |
| `new_values` | Valores novos (JSON) |
| `ip_address` | IP do cliente |
| `user_agent` | Browser/aplicação |
| `created_at` | Data/hora da operação |

### RN-AUD-03 — Operações auditadas

Mínimo obrigatório:

- Login / logout
- CRUD de utilizadores, clientes, empreendimentos, lotes
- Criação/cancelamento de reservas
- Criação/cancelamento de contratos
- Registo/estorno de pagamentos
- Emissão/cancelamento de recibos
- Alteração de preços
- Upload/eliminação de documentos
- Registo de despesas
- Alteração de parâmetros do sistema

### RN-AUD-04 — Consulta

Apenas **Administrador** e **Gerente** podem consultar logs de auditoria.

### RN-AUD-05 — Imutabilidade

Registos de auditoria **não podem ser alterados nem eliminados**.

---

## 13. Parâmetros do Sistema

Parâmetros configuráveis pela Administração:

| Parâmetro | Valor default | Regra |
|-----------|---------------|-------|
| `max_installment_months` | 6 | Prazo máximo de parcelamento |
| `min_installment_months` | 1 | Prazo mínimo (sem restrição = 1) |
| `late_penalty_rate` | 0.15 (15%) | Multa por atraso |
| `reservation_alert_days` | 15 | Intervalo de alerta de reserva |
| `default_currency` | Mt | Símbolo de apresentação da moeda |
| `max_upload_size_mb` | 10 | Tamanho máximo de upload |
| `company_name` | FGLC Grupo | Nome da empresa |

---

## 14. Numeração

| Entidade | Formato sugerido | Exemplo |
|----------|-----------------|---------|
| Cliente | `CLI-{sequencial}` | CLI-0001 |
| Contrato | `CT-{ano}-{sequencial}` | CT-2026-0042 |
| Recibo | `RC-{ano}-{sequencial}` | RC-2026-0103 |
| Pagamento | `PG-{ano}-{sequencial}` | PG-2026-0087 |
| Lote (Vila Cumbula) | `VC-{numero}` | VC-001 |

---

## Referências

| Documento | Descrição |
|-----------|-----------|
| [`PRD.md`](./PRD.md) | Product Requirements Document |
| [`ROADMAP.md`](./ROADMAP.md) | Roadmap de implementação |
| [`DATABASE.md`](./DATABASE.md) | Modelo de dados |

---

*Documento oficial FGLC ERP — FGLC Grupo. Versão 1.0.*
