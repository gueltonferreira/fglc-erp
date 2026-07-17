#!/usr/bin/env bash
# Daily backup wrapper: dump, validate, prune old files.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/lib.sh"

echo "[daily-backup] $(date -u +"%Y-%m-%dT%H:%M:%SZ") starting"
run_backup
prune_old_backups
echo "[daily-backup] completed"
