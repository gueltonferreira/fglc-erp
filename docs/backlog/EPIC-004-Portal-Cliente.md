# EPIC-004 — Portal Cliente

| Campo | Valor |
|-------|-------|
| Produto | FGLC Platform |
| Épico | Portal Cliente |
| Objetivo do épico | Permitir que clientes consultem contratos, pagamentos, recibos, documentos e lotes adquiridos |
| Estado geral | Planeado |
| Prioridade | Média |

---

## FEATURE-027 — Autenticação do Cliente

- **Objetivo:** Criar autenticação separada para clientes, vinculada ao registo de cliente.
- **Prioridade:** Alta
- **Dependências:** Clientes, Segurança, RBAC/escopo cliente.
- **Complexidade:** Alta
- **Tempo estimado:** 8–12 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Cliente autentica com credenciais próprias ou código de acesso.
  - Sessão de cliente é separada da sessão interna.
  - Cliente só acede aos seus próprios dados.
  - Recuperação de acesso é suportada.

---

## FEATURE-028 — Dashboard do Cliente

- **Objetivo:** Exibir resumo dos contratos, lotes, saldo em dívida e documentos disponíveis para o cliente.
- **Prioridade:** Alta
- **Dependências:** FEATURE-027, Contratos, Pagamentos, Documentos.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Cliente vê contratos activos e concluídos.
  - Cliente vê saldo em dívida e próximo vencimento.
  - Cliente vê lotes associados.
  - Dados apresentados pertencem apenas ao cliente autenticado.

---

## FEATURE-029 — Consulta de Contratos

- **Objetivo:** Permitir que o cliente consulte detalhes dos seus contratos.
- **Prioridade:** Alta
- **Dependências:** FEATURE-027, Contratos, Documentos.
- **Complexidade:** Média
- **Tempo estimado:** 4–6 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Cliente lista contratos próprios.
  - Cliente abre detalhe do contrato.
  - Valores contratuais, datas e estado são visíveis.
  - Contratos de outros clientes não são acessíveis.

---

## FEATURE-030 — Consulta de Pagamentos

- **Objetivo:** Permitir que o cliente consulte plano de pagamentos, valores pagos, pendentes e vencidos.
- **Prioridade:** Alta
- **Dependências:** FEATURE-027, Pagamentos, Multas por atraso.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Cliente vê prestações pagas, pendentes e vencidas.
  - Cliente vê recibos associados a pagamentos.
  - Saldos são calculados correctamente.
  - Acesso é restrito ao cliente autenticado.

---

## FEATURE-031 — Download de Documentos

- **Objetivo:** Permitir download de contratos, recibos e documentos associados ao cliente.
- **Prioridade:** Média
- **Dependências:** FEATURE-027, Documentos, Recibos.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Cliente lista documentos próprios.
  - Cliente faz download de documentos autorizados.
  - Downloads são auditados.
  - Documento de outro cliente não pode ser acedido.

---

## FEATURE-032 — Visualização de Lotes Adquiridos

- **Objetivo:** Mostrar ao cliente os lotes adquiridos, estado e dados cadastrais relevantes.
- **Prioridade:** Média
- **Dependências:** FEATURE-027, Lotes, Contratos, GIS opcional.
- **Complexidade:** Média
- **Tempo estimado:** 4–6 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Cliente vê lista de lotes associados aos seus contratos.
  - Estado do lote é visível.
  - Dados cadastrais básicos são apresentados.
  - Integração com mapa é opcional/futura.

---

## FEATURE-033 — Notificações ao Cliente

- **Objetivo:** Notificar cliente sobre vencimentos, recibos emitidos e documentos disponíveis.
- **Prioridade:** Média
- **Dependências:** FEATURE-027, Pagamentos, Documentos, Notificações.
- **Complexidade:** Alta
- **Tempo estimado:** 8–10 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Cliente recebe alerta de vencimento próximo.
  - Cliente recebe alerta de recibo emitido.
  - Cliente recebe alerta de documento novo.
  - Preferências de notificação podem ser configuradas.

---

## FEATURE-034 — Perfil do Cliente

- **Objetivo:** Permitir consulta do perfil do cliente sem permitir alteração directa de dados cadastrais.
- **Prioridade:** Baixa
- **Dependências:** FEATURE-027, Clientes.
- **Complexidade:** Baixa
- **Tempo estimado:** 2–3 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Cliente vê dados pessoais cadastrados.
  - Cliente não edita dados directamente.
  - Pode solicitar correcção de dados via atendimento.
  - Dados sensíveis são protegidos.

