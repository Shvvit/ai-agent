from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKUP = ROOT / "scripts" / "cloud-backup.sh"
RESTORE = ROOT / "scripts" / "cloud-restore.sh"


def test_cloud_backup_is_private_atomic_and_checksummed():
    script = BACKUP.read_text(encoding="utf-8")
    assert "umask 077" in script
    assert 'chmod 700 -- "$backup_dir"' in script
    assert "pg_dump --format=custom --no-owner --no-acl" in script
    assert "pg_restore --list" in script
    assert "mktemp" in script and 'mv -- "$tmp" "$target"' in script
    assert "sha256sum" in script
    assert "DATABASE_URL" in script
    assert "echo \"$DATABASE_URL\"" not in script


def test_cloud_restore_requires_integrity_and_explicit_target_confirmation():
    script = RESTORE.read_text(encoding="utf-8")
    assert "umask 077" in script
    assert '[[ -f "$backup" && ! -L "$backup" ]]' in script
    assert "hashlib.sha256()" in script
    assert "hmac.compare_digest" in script
    assert "fields[1].lstrip(\"*\") != backup.name" in script
    assert 'ASTRA_RESTORE_DATABASE_NAME' in script
    assert 'ASTRA_RESTORE_CONFIRM' in script
    assert 'pg_restore --clean --if-exists --no-owner --no-acl --exit-on-error' in script
    assert script.index('ASTRA_RESTORE_CONFIRM') < script.index('pg_restore --clean')


def test_cloud_backup_scripts_have_valid_bash_syntax():
    bash = shutil.which("bash")
    if not bash:
        return
    for script in (BACKUP, RESTORE):
        result = subprocess.run([bash, "-n", str(script)], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
