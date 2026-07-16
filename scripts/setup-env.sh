#!/usr/bin/env bash
# Cria e sincroniza ficheiros .env do FGLC ERP (inclui Google Maps).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ROOT_ENV="$ROOT/.env"
ROOT_EXAMPLE="$ROOT/.env.example"
FE_ENV="$ROOT/frontend/.env"
FE_EXAMPLE="$ROOT/frontend/.env.example"

ensure_file() {
  local target="$1"
  local example="$2"
  if [ ! -f "$target" ]; then
    cp "$example" "$target"
    echo "[setup-env] Criado $target"
  fi
}

ensure_var() {
  local file="$1"
  local key="$2"
  local default="${3:-}"
  if ! grep -q "^${key}=" "$file" 2>/dev/null; then
    echo "${key}=${default}" >> "$file"
    echo "[setup-env] Adicionado ${key} em $(basename "$file")"
  fi
}

read_var() {
  local file="$1"
  local key="$2"
  grep "^${key}=" "$file" 2>/dev/null | head -n1 | cut -d= -f2- || true
}

set_var() {
  local file="$1"
  local key="$2"
  local value="$3"
  if grep -q "^${key}=" "$file" 2>/dev/null; then
    if [[ "$OSTYPE" == "darwin"* ]]; then
      sed -i '' "s|^${key}=.*|${key}=${value}|" "$file"
    else
      sed -i "s|^${key}=.*|${key}=${value}|" "$file"
    fi
  else
    echo "${key}=${value}" >> "$file"
  fi
}

ensure_file "$ROOT_ENV" "$ROOT_EXAMPLE"
ensure_file "$FE_ENV" "$FE_EXAMPLE"

for key in VITE_API_URL VITE_PROXY_TARGET VITE_GOOGLE_MAPS_API_KEY VITE_GOOGLE_MAPS_MAP_ID; do
  ensure_var "$ROOT_ENV" "$key" ""
  ensure_var "$FE_ENV" "$key" ""
done

# Sincronizar VITE_* da raiz para frontend/.env (fonte única na raiz do monorepo)
for key in VITE_API_URL VITE_PROXY_TARGET VITE_GOOGLE_MAPS_API_KEY VITE_GOOGLE_MAPS_MAP_ID; do
  value="$(read_var "$ROOT_ENV" "$key")"
  set_var "$FE_ENV" "$key" "$value"
done

echo ""
echo "Ambiente configurado."
echo "  Raiz:     $ROOT_ENV"
echo "  Frontend: $FE_ENV"
echo ""
echo "Google Maps — coloque a chave API em:"
echo "  $ROOT_ENV"
echo "  variável: VITE_GOOGLE_MAPS_API_KEY=<sua-chave>"
echo ""
echo "Depois execute novamente este script ou reinicie o frontend (npm run dev)."
echo "Documentação completa: docs/GIS.md"
