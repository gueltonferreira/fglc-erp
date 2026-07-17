#!/usr/bin/env bash
# Install a daily 02:00 UTC cron job for FGLC ERP backups.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DAILY="$ROOT/scripts/backup/daily.sh"
LOG="${BACKUP_CRON_LOG:-/var/log/fglc-backup.log}"

if [[ ! -x "$DAILY" ]]; then
  chmod +x "$ROOT/scripts/backup/"*.sh
fi

CRON_LINE="0 2 * * * $DAILY >> $LOG 2>&1"

if crontab -l 2>/dev/null | grep -Fq "$DAILY"; then
  echo "Cron entry already installed for $DAILY"
  exit 0
fi

( crontab -l 2>/dev/null; echo "$CRON_LINE" ) | crontab -
echo "Installed cron entry:"
echo "  $CRON_LINE"
