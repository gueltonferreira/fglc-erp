# Release 0.1.1 — Importação de Dados Reais

**Estado:** Concluída  
**Data:** 2026-07-02  
**Objectivo:** Preparar a plataforma para receber os 759 lotes reais da Vila Cumbula.

## Módulo Data Import

Menu: **Administração → Importação** (`/admin/import`)

## Assistente (7 passos)

| Passo | Descrição |
|-------|-----------|
| 1 | Seleccionar empreendimento |
| 2 | Seleccionar ficheiro Excel (.xlsx) |
| 3 | Mapear colunas (automático + ajuste manual) |
| 4 | Validar dados |
| 5 | Pré-visualização |
| 6 | Importar |
| 7 | Relatório final |

## Campos importados (Lotes)

| Excel | Campo BD | Obrigatório |
|-------|----------|-------------|
| Código | `registry_number` | Sim, único |
| Quadra | `block` | Não |
| Número | `lot_number` | Sim |
| Tipo | `lot_type` | Não (default: residential) |
| Área | `area` | Sim, > 0 |
| Preço Base | `price` | Sim, > 0 |
| Estado | `status` | Não (default: available) |
| Observações | `notes` | Não |

## Validações

- Código obrigatório e único (ficheiro + base de dados)
- Área e preço positivos
- Quadra/Número únicos por empreendimento
- Erros bloqueiam a importação (passo 4)

## API

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| GET | `/api/v1/data-import/lots/template` | Download modelo Excel |
| GET | `/api/v1/data-import/lots/export?development_id=` | Exportar lotes |
| GET | `/api/v1/data-import/lots/fields` | Campos disponíveis |
| POST | `/api/v1/data-import/lots/parse` | Ler ficheiro (multipart) |
| POST | `/api/v1/data-import/lots/validate` | Validar dados |
| POST | `/api/v1/data-import/lots/import` | Executar importação |

## Relatório final

- Importados
- Ignorados (linhas vazias)
- Duplicados (já existentes)
- Erros
- Tempo de processamento (ms)

## Permissões

- `data_import.view` — ver assistente, validar, exportar
- `data_import.execute` — executar importação

Atribuídas a: Administrador, Gerente.

## Auditoria

Evento `data_import.lots` registado em `audit_logs` com contagens e tempo.

## Testes

- `backend/tests/test_lot_import_mapper.py`
- `backend/tests/test_lot_import_validator.py`

## Dependência

- `openpyxl==3.1.5` (leitura/escrita Excel)

## Sem dados fictícios

O modelo Excel contém apenas cabeçalhos e instruções — nenhuma linha de exemplo com dados inventados.
