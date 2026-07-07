# EPIC-005 — Administração

| Campo | Valor |
|-------|-------|
| Produto | FGLC Platform |
| Épico | Administração |
| Objetivo do épico | Gerir utilizadores, permissões, parâmetros, auditoria, configurações e fundação operacional da plataforma |
| Estado geral | Parcial |
| Prioridade | Alta |

---

## FEATURE-035 — Gestão de Utilizadores

- **Objetivo:** Manter utilizadores internos com perfis, estado activo/inactivo e acesso seguro.
- **Prioridade:** Alta
- **Dependências:** Autenticação, RBAC.
- **Complexidade:** Média
- **Tempo estimado:** 4–6 dias úteis
- **Estado:** Implementada
- **Critérios de Aceitação:**
  - Administrador cria, edita e desactiva utilizadores.
  - Utilizador tem perfil obrigatório.
  - Utilizador não pode eliminar/desactivar a própria conta.
  - Password respeita política mínima.

---

## FEATURE-036 — RBAC Avançado

- **Objetivo:** Evoluir permissões por perfil e overrides por utilizador, com UI administrativa completa.
- **Prioridade:** Alta
- **Dependências:** RBAC existente, Gestão de Utilizadores.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Parcial
- **Critérios de Aceitação:**
  - Administrador visualiza permissões por perfil.
  - Permissões podem ser atribuídas/removidas por perfil.
  - Overrides por utilizador são visíveis.
  - Alterações geram auditoria.

---

## FEATURE-037 — Parâmetros do Sistema

- **Objetivo:** Permitir configuração de parâmetros operacionais sem alteração de código.
- **Prioridade:** Alta
- **Dependências:** RBAC, Auditoria.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Parâmetros como multa, prazo de reserva e tamanho de upload são configuráveis.
  - Apenas Administrador altera parâmetros.
  - Alterações são auditadas.
  - Valores inválidos são rejeitados.

---

## FEATURE-038 — Auditoria Global

- **Objetivo:** Auditar todas as operações de escrita em entidades de negócio.
- **Prioridade:** Alta
- **Dependências:** Modelos de domínio, RBAC.
- **Complexidade:** Alta
- **Tempo estimado:** 8–12 dias úteis
- **Estado:** Parcial
- **Critérios de Aceitação:**
  - CRUDs de negócio geram `audit_logs`.
  - Log contém utilizador, entidade, valores antigos/novos, IP e user-agent quando disponíveis.
  - Logs são imutáveis.
  - Apenas Administrador e Gerente consultam auditoria.

---

## FEATURE-039 — Consulta de Auditoria

- **Objetivo:** Criar interface para consulta de logs de auditoria.
- **Prioridade:** Média
- **Dependências:** FEATURE-038, RBAC.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Logs filtráveis por utilizador, entidade, acção e período.
  - Detalhe mostra old/new values.
  - Exportação fica disponível para relatórios.
  - Acesso restrito a `audit.view`.

---

## FEATURE-040 — Seed Vila Cumbula

- **Objetivo:** Criar dados iniciais consistentes para o empreendimento piloto Vila Cumbula.
- **Prioridade:** Alta
- **Dependências:** Empreendimentos, Lotes, Clientes opcionais.
- **Complexidade:** Média
- **Tempo estimado:** 4–6 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Seed cria empreendimento Vila Cumbula.
  - Seed cria lotes iniciais sem duplicar dados.
  - Seed é idempotente.
  - Ambiente local fica pronto para demonstração.

---

## FEATURE-041 — Histórico de Preço de Lote

- **Objetivo:** Registar alterações de preço de lote com valor anterior, novo, utilizador e data.
- **Prioridade:** Alta
- **Dependências:** Lotes, Auditoria, RBAC.
- **Complexidade:** Média
- **Tempo estimado:** 5–7 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Apenas Administrador altera preço.
  - Alteração gera histórico dedicado.
  - Contratos existentes preservam preço original.
  - Histórico aparece no detalhe do lote.

---

## FEATURE-042 — Administração de Empreendimentos

- **Objetivo:** Melhorar gestão de empreendimentos com validações, estados e bloqueios por dependência.
- **Prioridade:** Média
- **Dependências:** Empreendimentos, Lotes, Auditoria.
- **Complexidade:** Média
- **Tempo estimado:** 4–6 dias úteis
- **Estado:** Parcial
- **Critérios de Aceitação:**
  - Empreendimento com lotes não pode ser eliminado fisicamente.
  - Estados seguem `planning`, `selling`, `completed`, `cancelled`.
  - Alterações geram auditoria.
  - Listagens suportam filtros avançados.

---

## FEATURE-043 — Qualidade e CI/CD

- **Objetivo:** Automatizar validações de qualidade em pipeline CI/CD.
- **Prioridade:** Média
- **Dependências:** Ferramentas de qualidade configuradas, repositório Git remoto.
- **Complexidade:** Média
- **Tempo estimado:** 4–6 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Pipeline executa lint, typecheck e testes.
  - Build falha se testes críticos falharem.
  - Migrações Alembic são verificadas.
  - Frontend gera build de produção.

---

## FEATURE-044 — Monitorização e Logs

- **Objetivo:** Adicionar logs estruturados, health checks detalhados e métricas operacionais.
- **Prioridade:** Média
- **Dependências:** Infraestrutura, Backend, Frontend.
- **Complexidade:** Média
- **Tempo estimado:** 5–8 dias úteis
- **Estado:** Planeada
- **Critérios de Aceitação:**
  - Backend emite logs estruturados.
  - Health check inclui DB e versão da aplicação.
  - Erros críticos são rastreáveis.
  - Métricas podem alimentar dashboard técnico.

