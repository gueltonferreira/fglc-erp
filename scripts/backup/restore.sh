#!/usr/bin/env bash
# Restore PostgreSQL backup for FGLC ERP.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/lib.sh"

FILE=""
TARGET_DB=""
CONFIRM=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --file)
      FILE="$2"
      shift 2
      ;;
    --file=*)
      FILE="${1#*=}"
      shift
      ;;
    --target-db)
      TARGET_DB="$2"
      shift 2
      ;;
    --target-db=*)
      TARGET_DB="${1#*=}"
      shift
      ;;
    --yes-i-restore-production)
      CONFIRM=1
      shift
      ;;
    -h|--help)
      cat <<'EOF'
Usage: scripts/backup/restore.sh --file backups/fglc_erp_YYYYMMDD_HHMMSS.dump [--target-db name]

Restores a validated pg_dump custom-format archive.
Production restore to POSTGRES_DB requires --yes-i-restore-production.
EOF
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      exit 2
      ;;
  esac
done

if [[ -z "$FILE" ]]; then
  echo "--file is required" >&2
  exit 2
fi

load_env
require_tools

validate_backup "$FILE" >/dev/null

DB_NAME="$(PYTHONPATH="$BACKEND" "$PYTHON_BIN" -c "from app.scripts.backup_tools import resolve_pg_connection; print(resolve_pg_connection().database)")"
RESTORE_DB="${TARGET_DB:-$DB_NAME}"

if [[ "$RESTORE_DB" == "$DB_NAME" && "$CONFIRM" -ne 1 ]]; then
  cat >&2 <<EOF
Refusing to restore into production database '$RESTORE_DB' without confirmation.
Re-run with: --yes-i-restore-production
Or restore into a staging database with: --target-db fglc_erp_restore_test
(The target database is created automatically when it does not exist.)
EOF
  exit 1
fi

echo "[restore] Restoring $FILE into database '$RESTORE_DB'…"
require_tools
PYTHONPATH="$BACKEND" BACKUP_FILE="$FILE" RESTORE_TARGET_DB="$RESTORE_DB" "$PYTHON_BIN" - <<'PY'
import os
from pathlib import Path

from app.scripts.backup_tools import pg_restore_custom, resolve_pg_connection

backup_path = Path(os.environ["BACKUP_FILE"]).expanduser().resolve()
target_db = os.environ["RESTORE_TARGET_DB"]
conn = resolve_pg_connection()
pg_restore_custom(backup_path, conn, target_database=target_db)
print(f"restored into {target_db}")
PY

echo "[restore] Done."
