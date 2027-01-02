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


def test_cloud_backup_restore_roundtrip_on_isolated_postgres_database(tmp_path, monkeypatch):
    """Exercise the real dump/checksum/restore scripts against a disposable CI database."""
    import os
    import uuid
    from urllib.parse import urlsplit, urlunsplit

    if os.environ.get("ASTRA_RUN_CLOUD_RESTORE_INTEGRATION") != "1":
        import pytest
        pytest.skip("Wymaga jawnie włączonej, izolowanej bazy PostgreSQL CI.")

    import psycopg
    from psycopg import sql

    base_url = os.environ["DATABASE_URL"]
    parsed = urlsplit(base_url)
    database_name = "astra_restore_" + uuid.uuid4().hex[:16]
    admin_url = urlunsplit(parsed._replace(path="/postgres"))
    target_url = urlunsplit(parsed._replace(path=f"/{database_name}"))

    with psycopg.connect(admin_url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database_name)))

    try:
        with psycopg.connect(target_url) as db:
            db.execute("CREATE TABLE restore_probe (id integer PRIMARY KEY, value text NOT NULL)")
            db.execute("INSERT INTO restore_probe(id, value) VALUES (1, 'before-backup')")

        backup_dir = tmp_path / "private-backups"
        pg_client_dir = tmp_path / "postgres-client-16"
        pg_client_dir.mkdir()
        # Use the same PostgreSQL major version as the disposable CI service.
        # Newer pg_restore clients emit SET options unsupported by older servers.
        for executable in ("pg_dump", "pg_restore"):
            wrapper = pg_client_dir / executable
            wrapper.write_text(
                "#!/usr/bin/env bash\\n"
                "set -Eeuo pipefail\\n"
                f'exec docker run --rm --network host --user "$(id -u):$(id -g)" '
                f'-v /tmp:/tmp postgres:16 {executable} "$@"\\n',
                encoding="utf-8",
            )
            wrapper.chmod(0o700)
        env = os.environ.copy()
        env["DATABASE_URL"] = target_url
        env["PATH"] = str(pg_client_dir) + os.pathsep + env.get("PATH", "")
        backup_result = subprocess.run(
            ["bash", str(BACKUP), str(backup_dir)],
            env=env, capture_output=True, text=True, timeout=60, check=False,
        )
        assert backup_result.returncode == 0, "Cloud backup script failed in isolated PostgreSQL CI."
        dumps = list(backup_dir.glob("astra-cloud-*.dump"))
        assert len(dumps) == 1
        dump = dumps[0]
        assert dump.stat().st_mode & 0o777 == 0o600
        assert dump.with_name(dump.name + ".sha256").is_file()

        with psycopg.connect(target_url) as db:
            db.execute("UPDATE restore_probe SET value='changed-after-backup' WHERE id=1")

        restore_env = env.copy()
        restore_env["ASTRA_RESTORE_DATABASE_NAME"] = database_name
        restore_env["ASTRA_RESTORE_CONFIRM"] = f"RESTORE:{database_name}"

        wrong_target_env = restore_env.copy()
        wrong_target_env["ASTRA_RESTORE_DATABASE_NAME"] = "not-the-target-database"
        wrong_target = subprocess.run(
            ["bash", str(RESTORE), str(dump)],
            env=wrong_target_env, capture_output=True, text=True, timeout=60, check=False,
        )
        assert wrong_target.returncode != 0, "Restore accepted a mismatched database-name confirmation."

        checksum_path = dump.with_name(dump.name + ".sha256")
        valid_checksum = checksum_path.read_text(encoding="ascii")
        checksum_path.write_text("0" * 64 + "  " + dump.name + "\n", encoding="ascii")
        tampered_checksum = subprocess.run(
            ["bash", str(RESTORE), str(dump)],
            env=restore_env, capture_output=True, text=True, timeout=60, check=False,
        )
        assert tampered_checksum.returncode != 0, "Restore accepted a tampered backup checksum."
        checksum_path.write_text(valid_checksum, encoding="ascii")

        with psycopg.connect(target_url) as db:
            unchanged = db.execute("SELECT value FROM restore_probe WHERE id=1").fetchone()
        assert unchanged == ("changed-after-backup",), "Rejected restore modified the target database."

        restore_result = subprocess.run(
            ["bash", str(RESTORE), str(dump)],
            env=restore_env, capture_output=True, text=True, timeout=60, check=False,
        )
        assert restore_result.returncode == 0, "Cloud restore script failed in isolated PostgreSQL CI."

        with psycopg.connect(target_url) as db:
            row = db.execute("SELECT value FROM restore_probe WHERE id=1").fetchone()
        assert row == ("before-backup",)
    finally:
        with psycopg.connect(admin_url, autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(database_name)))
