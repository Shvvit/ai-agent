from __future__ import annotations

import sqlite3
from contextlib import closing

import pytest

from storage.backup import BackupError, create_backup, restore_backup


def _database(path, value):
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE sample(value TEXT)")
        db.execute("INSERT INTO sample VALUES (?)", (value,))
        db.commit()


def test_backup_is_consistent_and_restorable(tmp_path):
    original = tmp_path / "astra.db"
    backup = tmp_path / "backup.db"
    restored = tmp_path / "restored.db"
    _database(original, "before")
    assert create_backup(original, backup) == backup
    _database(restored, "placeholder")
    restore_backup(backup, restored)
    with closing(sqlite3.connect(restored)) as db:
        assert db.execute("SELECT value FROM sample").fetchone()[0] == "before"


def test_backup_and_restore_escape_reserved_uri_path_characters(tmp_path):
    # '#' and '%' are legal on Windows and must be escaped in SQLite file URIs.
    original = tmp_path / "astra # 100%.db"
    backup = tmp_path / "backup # 100%.db"
    restored = tmp_path / "restored # 100%.db"
    _database(original, "path-safe")
    _database(restored, "placeholder")

    assert create_backup(original, backup) == backup
    assert restore_backup(backup, restored) == restored

    with closing(sqlite3.connect(restored)) as db:
        assert db.execute("SELECT value FROM sample").fetchone()[0] == "path-safe"


def test_backup_rejects_same_source_and_target(tmp_path):
    database = tmp_path / "astra.db"
    _database(database, "data")
    with pytest.raises(ValueError):
        create_backup(database, database)
    with pytest.raises(ValueError):
        restore_backup(database, database)


def test_restore_rejects_corrupt_backup(tmp_path):
    backup = tmp_path / "bad.db"
    backup.write_bytes(b"not sqlite")
    with pytest.raises(BackupError):
        restore_backup(backup, tmp_path / "target.db")


def test_restore_refuses_target_with_sqlite_sidecars(tmp_path):
    backup = tmp_path / "backup.db"
    target = tmp_path / "target.db"
    _database(backup, "backup")
    _database(target, "live")
    sidecar = tmp_path / "target.db-wal"
    sidecar.write_bytes(b"uncheckpointed state")

    with pytest.raises(BackupError, match="sidecar"):
        restore_backup(backup, target)

    assert sidecar.read_bytes() == b"uncheckpointed state"
    with closing(sqlite3.connect(target)) as db:
        assert db.execute("SELECT value FROM sample").fetchone()[0] == "live"
