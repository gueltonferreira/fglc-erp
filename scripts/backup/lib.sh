#!/usr/bin/env bash
# Shared helpers for FGLC ERP PostgreSQL backup/restore scripts.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
BACKEND="$ROOT/backend"
BACKUP_DIR="${BACKUP_DIR:-$ROOT/backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-30}"

load_env() {
  # Python backup_tools reads .env via pydantic-settings (handles spaces/special chars).
  :
}

require_tools() {
  if [[ -x "$BACKEND/.venv/bin/python" ]]; then
    PYTHON_BIN="$BACKEND/.venv/bin/python"
  else
    PYTHON_BIN="$(command -v python3)"
  fi
  if [[ -z "$PYTHON_BIN" ]]; then
    echo "python3 is required" >&2
    exit 1
  fi
  if [[ -z "${BACKUP_DOCKER_CONTAINER:-}" ]] && ! command -v pg_dump >/dev/null 2>&1; then
    if ! command -v docker >/dev/null 2>&1; then
      echo "Install PostgreSQL client tools (pg_dump/pg_restore) or run via Docker." >&2
      exit 1
    fi
  fi
}

run_backup() {
  local output="${1:-}"
  load_env
  require_tools
  mkdir -p "$BACKUP_DIR"
  export BACKUP_DIR
  export BACKUP_OUTPUT="${output}"
  PYTHONPATH="$BACKEND" "$PYTHON_BIN" - <<'PY'
import os
from pathlib import Path

from app.scripts.backup_tools import (
    default_backup_path,
    pg_dump_custom,
    resolve_pg_connection,
    validate_backup_file,
    write_manifest,
)

output = os.environ.get("BACKUP_OUTPUT", "").strip()
output_dir = Path(os.environ["BACKUP_DIR"])
backup_path = Path(output) if output else default_backup_path(output_dir)
conn = resolve_pg_connection()
pg_dump_custom(backup_path, conn)
manifest = write_manifest(backup_path, conn)
result = validate_backup_file(backup_path, manifest_path=manifest)
print(backup_path)
print(manifest)
print(f"validated entries={result['entry_count']} size={result['size_bytes']}")
PY
}

validate_backup() {
  local file="$1"
  load_env
  require_tools
  PYTHONPATH="$BACKEND" "$PYTHON_BIN" -m app.scripts.backup_tools validate "$file"
}

prune_old_backups() {
  load_env
  find "$BACKUP_DIR" -type f \( -name '*.dump' -o -name '*.dump.manifest.json' \) -mtime +"$RETENTION_DAYS" -print -delete || true
}
