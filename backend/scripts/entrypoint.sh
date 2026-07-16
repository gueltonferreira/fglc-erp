#!/usr/bin/env sh
set -e

cd "$(dirname "$0")/.."

echo "[entrypoint] A aplicar migrations Alembic…"
alembic upgrade head

echo "[entrypoint] A sincronizar catálogo RBAC…"
python -m app.scripts.seed_rbac

echo "[entrypoint] A purgar lotes legacy/demo Vila Cumbula…"
python -m app.scripts.purge_vila_cumbula_legacy

echo "[entrypoint] A sincronizar parcelamento Vila Cumbula (GIS)…"
python -m app.scripts.sync_vila_cumbula_gis

if [ "${APP_ENV:-development}" = "development" ] && [ "${SEED_DEMO:-false}" = "true" ]; then
  echo "[entrypoint] A carregar dados demo…"
  python -m app.scripts.seed_demo
fi

echo "[entrypoint] A iniciar servidor…"
exec "$@"
