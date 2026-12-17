#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

: "${DATABASE_URL:?DATABASE_URL is required}"
command -v pg_dump >/dev/null 2>&1 || { echo "pg_dump is required (install PostgreSQL client tools)." >&2; exit 1; }
command -v pg_restore >/dev/null 2>&1 || { echo "pg_restore is required (install PostgreSQL client tools)." >&2; exit 1; }

backup_dir="${1:-$HOME/astra-cloud-backups}"
mkdir -p -- "$backup_dir"
chmod 700 -- "$backup_dir"
backup_dir="$(cd -- "$backup_dir" && pwd -P)"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
target="$backup_dir/astra-cloud-$stamp.dump"
[[ ! -e "$target" && ! -L "$target" ]] || { echo "Backup target already exists." >&2; exit 1; }
tmp="$(mktemp "$backup_dir/.astra-cloud-backup.XXXXXX")"
trap 'rm -f -- "$tmp"' EXIT

pg_dump --format=custom --no-owner --no-acl --file "$tmp" "$DATABASE_URL"
pg_restore --list "$tmp" >/dev/null
mv -- "$tmp" "$target"
trap - EXIT
chmod 600 -- "$target"
(cd -- "$backup_dir" && sha256sum -- "$(basename -- "$target")") > "$target.sha256"
chmod 600 -- "$target.sha256"
printf 'Backup created: %s\n' "$target"
printf 'Checksum: %s.sha256\n' "$target"
