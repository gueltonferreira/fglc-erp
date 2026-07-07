# FGLC ERP

Sistema ERP profissional para gestão empresarial integrada.

## Stack Tecnológica

| Camada | Tecnologias |
|--------|-------------|
| Frontend | React 19, Vite, TailwindCSS, React Router, Axios, React Hook Form, Zod |
| Backend | Python, FastAPI, SQLAlchemy, Alembic, JWT |
| Banco de Dados | PostgreSQL |
| Infraestrutura | Docker, Docker Compose |

## Estrutura do Projeto

```
fglc-erp/
├── backend/          # API FastAPI
├── frontend/         # Aplicação React
├── database/         # Scripts de inicialização do banco
├── docs/             # Documentação
├── uploads/          # Arquivos enviados
├── docker/           # Configurações Docker adicionais
└── docker-compose.yml
```

## Início Rápido

### Pré-requisitos

- Docker e Docker Compose
- Node.js 22+ (desenvolvimento local do frontend)
- Python 3.12+ (desenvolvimento local do backend)

### Com Docker (recomendado)

```bash
# Copiar variáveis de ambiente
cp .env.example .env

# Subir todos os serviços
docker compose up --build
```

Acesse:
- **Frontend:** http://localhost:5173
- **API:** http://localhost:8000
- **Documentação API:** http://localhost:8000/api/docs

### Docker para Produção

```bash
cp .env.example .env
# Edite SECRET_KEY, POSTGRES_PASSWORD, CORS_ORIGINS e demais variáveis sensíveis.
docker compose -f docker-compose.prod.yml up --build -d
```

Em produção, o frontend é compilado com Vite e servido pelo Nginx na porta `80`, com proxy para a API FastAPI.

### Credenciais padrão

| Campo | Valor |
|-------|-------|
| E-mail | admin@fglc.com |
| Senha | Admin@123 |

## Desenvolvimento Local

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
# Para dev local, aponte a base de dados para localhost:
export DATABASE_URL=postgresql+asyncpg://fglc:fglc_secret@localhost:5432/fglc_erp
alembic upgrade head
python -m app.scripts.seed_rbac   # semeia permissões, perfis e utilizadores
python -m app.scripts.seed_demo   # (opcional) dados de demonstração: Vila Cumbula
uvicorn app.main:app --reload
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## Qualidade de Código

O repositório inclui ferramentas de lint, formatação, tipagem e testes. Nenhuma
regra de negócio é alterada por estas ferramentas — apenas estilo, tipagem e testes.

### Backend (`backend/`)

```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements-dev.txt

ruff check .        # lint + ordenação de imports
black .             # formatação
mypy app            # tipagem estática
pytest              # testes (tests/)
```

Configuração centralizada em `backend/pyproject.toml`.

### Frontend (`frontend/`)

```bash
cd frontend
npm install

npm run lint          # ESLint
npm run format        # Prettier (escrita)
npm run format:check  # Prettier (verificação)
npm run typecheck     # TypeScript (strict)
npm run test          # Vitest (watch)
npm run test:run      # Vitest (uma execução)
```

TypeScript já corre em modo `strict`; Prettier e ESLint estão integrados via
`eslint-config-prettier`.

### Git Hooks (pre-commit)

Os hooks estão definidos em `.pre-commit-config.yaml` e cobrem backend e frontend.

```bash
pip install pre-commit        # ou: pip install -r backend/requirements-dev.txt
pre-commit install            # instala o hook de commit
pre-commit run --all-files    # executa em todo o repositório
```

> Os hooks de frontend usam a toolchain local (`npx --no-install ...`), por isso
> execute `npm install` em `frontend/` antes de commitar.

## API Endpoints

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| POST | `/api/v1/auth/login` | Autenticação |
| POST | `/api/v1/auth/refresh` | Renovar token |
| GET | `/api/v1/auth/me` | Dados do utilizador logado |
| GET | `/api/v1/auth/permissions` | Permissões do utilizador |
| POST | `/api/v1/auth/logout` | Logout |
| GET | `/api/v1/roles` | Listar perfis (admin) |
| GET | `/health` | Health check |

### Perfis padrão

| Perfil | E-mail | Senha |
|--------|--------|-------|
| Administrador | admin@fglc.com | Admin@123 |
| Gerente | gerente@fglc.com | Gerente@123 |
| Comercial | comercial@fglc.com | Comercial@123 |
| Caixa | caixa@fglc.com | Caixa@123 |

## Licença

Proprietário — FGLC ERP
