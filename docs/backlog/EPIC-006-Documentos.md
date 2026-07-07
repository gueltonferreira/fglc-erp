# EPIC-006 — Documentos

| Campo | Valor |
|-------|-------|
| Produto | FGLC Platform |
| Épico | Documentos |
| Objetivo do épico | Gerir upload, associação, consulta, validação e download de documentos de negócio |
| Estado geral | Planeado |
| Prioridade | Alta |

---

## FEATURE-045 — API de Documentos

- **Objetivo:** Criar API para upload, listagem, consulta e eliminação controlada de documentos.
- **Prioridade:** Alta
- **Dependências:** Modelo `documents`, Upload storage, RBAC.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Documento pode ser enviado com tipo e entidade associada.
  - Cada documento pertence a exactamente uma entidade.
  - Tipos e tamanho máximo são validados.
  - Eliminação exige permissão elevada.

---

## FEATURE-046 — Upload de Documentos no Frontend

- **Objetivo:** Criar componentes React para upload e gestão de documentos por entidade.
- **Prioridade:** Alta
- **Dependências:** FEATURE-045, Design System.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Utilizador faz upload via formulário.
  - Progresso e erro de upload são visíveis.
  - Lista de documentos aparece no detalhe da entidade.
  - Acções respeitam permissões.

---

## FEATURE-047 — Documentos de Cliente

- **Objetivo:** Associar documentos pessoais e fiscais ao cadastro do cliente.
- **Prioridade:** Alta
- **Dependências:** FEATURE-045, Clientes.
- **Complexidade:** Média
- **Tempo estimado:** 3–5 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Documento pode ser associado ao cliente.
  - Tipos como identificação e NUIT são suportados.
  - Documentos aparecem no detalhe do cliente.
  - Download exige permissão de visualização de cliente/documento.

---

## FEATURE-048 — Documentos de Contrato

- **Objetivo:** Associar contrato digitalizado, anexos e documentos jurídicos ao contrato de venda.
- **Prioridade:** Alta
- **Dependências:** FEATURE-001, FEATURE-045, Contratos.
- **Complexidade:** Média
- **Tempo estimado:** 4–6 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Documento pode ser associado ao contrato.
  - Contrato assinado pode ter PDF anexado.
  - Documentos são visíveis no detalhe da venda/contrato.
  - Operação é auditada.

---

## FEATURE-049 — Anexos Obrigatórios por Workflow

- **Objetivo:** Definir documentos obrigatórios para transições específicas do workflow.
- **Prioridade:** Alta
- **Dependências:** FEATURE-045, Workflow Engine.
- **Complexidade:** Alta
- **Tempo estimado:** 8–10 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Workflow valida documentos obrigatórios antes da transição.
  - UI mostra requisitos documentais pendentes.
  - Transição bloqueada retorna erro claro.
  - Regras podem variar por processo e estado.

---

## FEATURE-050 — Geração PDF de Recibos

- **Objetivo:** Gerar PDF de recibos emitidos no registo de pagamento.
- **Prioridade:** Média
- **Dependências:** FEATURE-012, FEATURE-045.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Recibo emitido gera PDF.
  - PDF fica associado ao recibo como documento.
  - PDF pode ser descarregado por utilizador autorizado.
  - Numeração do recibo aparece no PDF.

---

## FEATURE-051 — Geração PDF de Contratos

- **Objetivo:** Gerar minuta/PDF de contrato com dados do cliente, lote, preço e plano de pagamentos.
- **Prioridade:** Média
- **Dependências:** FEATURE-009, FEATURE-045.
- **Complexidade:** Alta
- **Tempo estimado:** 8–12 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Contrato gera documento PDF a partir de template.
  - PDF contém dados do cliente, lote, preço, modalidade e prestações.
  - Documento gerado fica associado ao contrato.
  - Template pode ser versionado futuramente.

---

## FEATURE-052 — Controlo de Tipos e Tamanho

- **Objetivo:** Validar extensões, MIME type e tamanho máximo configurável por documento.
- **Prioridade:** Alta
- **Dependências:** FEATURE-045, Parâmetros do Sistema.
- **Complexidade:** Baixa
- **Tempo estimado:** 2–3 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Apenas PDF, JPG, PNG, DOC, DOCX, XLS e XLSX são aceites.
  - Tamanho máximo default é 10 MB.
  - Erro de validação é claro para o utilizador.
  - Configuração pode ser alterada por parâmetro.

---

## FEATURE-053 — Auditoria Documental

- **Objetivo:** Auditar upload, download e eliminação de documentos.
- **Prioridade:** Média
- **Dependências:** FEATURE-045, Auditoria Global.
- **Complexidade:** Média
- **Tempo estimado:** 4–6 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Upload gera log de auditoria.
  - Download gera log quando documento é sensível.
  - Eliminação lógica gera log com justificativa.
  - Logs incluem utilizador, data e entidade associada.

---

## FEATURE-054 — Portal de Documentos do Cliente

- **Objetivo:** Disponibilizar documentos autorizados no Portal do Cliente.
- **Prioridade:** Média
- **Dependências:** EPIC-004, FEATURE-045, FEATURE-031.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Cliente vê apenas documentos associados aos seus contratos/recibos.
  - Download respeita escopo do cliente.
  - Documento eliminado internamente deixa de aparecer.
  - Acesso é registado quando aplicável.

