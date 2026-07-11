#!/usr/bin/env sh
set -e

cd "$(dirname "$0")/.."

echo "[entrypoint] A aplicar migrations Alembic…"
alembic upgrade head

echo "[entrypoint] A sincronizar catálogo RBAC…"
python -m app.scripts.seed_rbac

if [ "${APP_ENV:-development}" = "development" ] && [ "${SEED_DEMO:-true}" = "true" ]; then
  echo "[entrypoint] A carregar dados demo…"
  python -m app.scripts.seed_demo
fi

echo "[entrypoint] A iniciar servidor…"
exec "$@"
