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

python - "$backup" "$backup.sha256" <<'PY'
import hashlib
import hmac
import string
import sys
from pathlib import Path

backup = Path(sys.argv[1])
sidecar = Path(sys.argv[2])
try:
    fields = sidecar.read_text(encoding="ascii").strip().split(maxsplit=1)
    if len(fields) != 2 or len(fields[0]) != 64:
        raise ValueError
    if any(char not in string.hexdigits for char in fields[0]):
        raise ValueError
    if fields[1].lstrip("*") != backup.name:
        raise ValueError
    digest = hashlib.sha256()
    with backup.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    if not hmac.compare_digest(digest.hexdigest(), fields[0].lower()):
        raise ValueError
except (OSError, UnicodeError, ValueError):
    print("Backup checksum mismatch or malformed checksum file.", file=sys.stderr)
    raise SystemExit(1)
PY
pg_restore --list "$backup" >/dev/null
echo "Restoring into the explicitly confirmed database: $db_name"
pg_restore --clean --if-exists --no-owner --no-acl --exit-on-error --dbname "$DATABASE_URL" "$backup"
echo "Restore completed. Run application and data-integrity checks before reopening traffic."
