# FGLC ERP — Production Backup & Restore

Protect production data before real operations begin. These procedures target the PostgreSQL database used by FGLC ERP (default: `fglc_erp`).

## Overview

| Item | Value |
|------|-------|
| **Format** | PostgreSQL custom archive (`pg_dump -Fc`) |
| **Default directory** | `backups/` (repo root, git-ignored) |
| **Manifest** | Sidecar `*.dump.manifest.json` with SHA-256 checksum |
| **RPO (target)** | 24 hours (daily backup at 02:00 UTC) |
| **RTO (target)** | 4 hours (manual restore + smoke test) |

## Prerequisites

- PostgreSQL client tools: `pg_dump`, `pg_restore`
- Or Docker with the running database container (`fglc-db-prod` / `fglc-db`)
- `.env` configured with `POSTGRES_*` or `DATABASE_URL`

Optional environment variables:

| Variable | Default | Purpose |
|----------|---------|---------|
| `BACKUP_DIR` | `./backups` | Output directory |
| `BACKUP_RETENTION_DAYS` | `30` | Daily prune age |
| `BACKUP_DOCKER_CONTAINER` | auto-detect | Force docker exec target |
| `BACKUP_CRON_LOG` | `/var/log/fglc-backup.log` | Cron log path |

## 1. Manual backup

```bash
./scripts/backup/backup.sh
```

Custom output path:

```bash
./scripts/backup/backup.sh --output /var/backups/fglc_erp_manual.dump
```

Each run:

1. Creates `backups/<db>_YYYYMMDD_HHMMSS.dump`
2. Writes manifest JSON with checksum
3. Validates archive via `pg_restore --list`

Validate an existing file:

```bash
cd backend
PYTHONPATH=. python3 -m app.scripts.backup_tools validate ../backups/fglc_erp_YYYYMMDD_HHMMSS.dump
```

## 2. Automatic daily backup

Run once on the production host:

```bash
chmod +x scripts/backup/*.sh
./scripts/backup/install-cron.sh
```

This installs:

```cron
0 2 * * * /path/to/fglc-erp/scripts/backup/daily.sh >> /var/log/fglc-backup.log 2>&1
```

`daily.sh` performs backup + validation + retention prune (`BACKUP_RETENTION_DAYS`).

### Docker Compose production

When PostgreSQL runs only inside Docker, scripts auto-detect `fglc-db-prod` or `fglc-db` and use `docker exec` / `docker cp`. Ensure the host has:

- Docker CLI access to the DB container
- `pg_restore` on the host for validation (client tools package)

## 3. Restore

**Staging / verification** (recommended first):

```bash
./scripts/backup/restore.sh \
  --file backups/fglc_erp_YYYYMMDD_HHMMSS.dump \
  --target-db fglc_erp_restore_test
```

The restore script creates the target database automatically when it does not exist.

**Production** (destructive — replaces current data):

```bash
./scripts/backup/restore.sh \
  --file backups/fglc_erp_YYYYMMDD_HHMMSS.dump \
  --yes-i-restore-production
```

Restore always validates the backup archive before applying it.

Post-restore checklist:

1. `curl -sf http://localhost:8000/health | jq .`
2. Confirm `"auth": {"ready": true}`
3. Login smoke test: `admin@fglc.com`
4. Run `./scripts/rc1_lot_sale_gate.sh` on staging before production cutover

## 4. Off-site copies

Copy validated `.dump` + `.manifest.json` pairs to secure off-site storage (S3, NAS, encrypted volume). Verify checksum after transfer:

```bash
shasum -a 256 backups/fglc_erp_YYYYMMDD_HHMMSS.dump
# compare with manifest checksum_sha256
```

## 5. Automated validation (CI / dev)

```bash
cd backend
.venv/bin/pytest tests/test_backup_restore.py -q
```

Tests cover:

- Backup archive validation (`pg_restore --list`)
- Manifest checksum verification
- Full round-trip: seed → dump → restore to blank DB → admin user exists

## Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| `pg_dump: command not found` | Client tools missing | Install PostgreSQL client or use Docker container |
| `Refusing to restore into production` | Safety guard | Use `--target-db` for staging or `--yes-i-restore-production` |
| `DATABASE_URL host "db"` outside Docker | Native dev with Compose `.env` | Use `localhost` in `DATABASE_URL` |
| Empty backup file | DB unreachable | Check postgres service / credentials |

## Related

- Company settings UI: Settings → Backup (frequency/retention metadata)
- Release rollback: `docs/05_RELEASE.md`
- RC1 Phase 7 gate: `docs/07_TESTING.md`
