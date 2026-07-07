# Docker

Configurações adicionais de Docker para ambientes de produção e staging.

## Produção

Para deploy em produção, ajuste as seguintes variáveis no `.env`:

- `SECRET_KEY` — chave segura gerada aleatoriamente
- `DEBUG=false`
- `APP_ENV=production`
- `CORS_ORIGINS` — domínios permitidos

Suba o ambiente de produção com:

```bash
docker compose -f docker-compose.prod.yml up --build -d
```

Este modo usa:

- Backend FastAPI sem hot reload
- Frontend React compilado em arquivos estáticos
- Nginx como servidor web e proxy reverso para `/api`

## Volumes

- `postgres_data` — dados persistentes do PostgreSQL
- `./uploads` — arquivos enviados pela aplicação

## Rede

Todos os serviços comunicam-se via rede interna do Docker Compose.
