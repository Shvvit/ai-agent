#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

: "${DATABASE_URL:?DATABASE_URL is required}"
backup="${1:?Usage: cloud-restore.sh BACKUP.dump}"
[[ -f "$backup" && ! -L "$backup" ]] || { echo "Backup must be a regular, non-symlink file." >&2; exit 1; }
[[ -f "$backup.sha256" && ! -L "$backup.sha256" ]] || { echo "Matching SHA-256 file is required." >&2; exit 1; }
command -v pg_restore >/dev/null 2>&1 || { echo "pg_restore is required (install PostgreSQL client tools)." >&2; exit 1; }

db_name="$(python -c 'import os; from urllib.parse import urlsplit; print(urlsplit(os.environ["DATABASE_URL"]).path.lstrip("/"))')"
[[ -n "$db_name" ]] || { echo "Could not determine target database name." >&2; exit 1; }
[[ "${ASTRA_RESTORE_DATABASE_NAME:-}" == "$db_name" ]] || {
  echo "Set ASTRA_RESTORE_DATABASE_NAME to the exact target database name: $db_name" >&2
  exit 1
}
[[ "${ASTRA_RESTORE_CONFIRM:-}" == "RESTORE:$db_name" ]] || {
  echo "Destructive restore blocked. Set ASTRA_RESTORE_CONFIRM=RESTORE:$db_name after verifying the target." >&2
  exit 1
}

(cd -- "$(dirname -- "$backup")" && sha256sum --check --status "$(basename -- "$backup").sha256") || { echo "Backup checksum mismatch." >&2; exit 1; }
pg_restore --list "$backup" >/dev/null
echo "Restoring into the explicitly confirmed database: $db_name"
pg_restore --clean --if-exists --no-owner --no-acl --exit-on-error --dbname "$DATABASE_URL" "$backup"
echo "Restore completed. Run application and data-integrity checks before reopening traffic."
