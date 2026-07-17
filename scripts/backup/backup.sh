#!/usr/bin/env bash
# Manual PostgreSQL backup for FGLC ERP.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/lib.sh"

OUTPUT=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --output)
      OUTPUT="$2"
      shift 2
      ;;
    --output=*)
      OUTPUT="${1#*=}"
      shift
      ;;
    -h|--help)
      cat <<'EOF'
Usage: scripts/backup/backup.sh [--output /path/to/backup.dump]

Creates a compressed PostgreSQL custom-format dump under backups/ by default,
writes a manifest JSON sidecar, and validates the archive before finishing.
EOF
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      exit 2
      ;;
  esac
done

export BACKUP_OUTPUT="$OUTPUT"
echo "[backup] Starting manual backup…"
run_backup "$OUTPUT"
echo "[backup] Done."
