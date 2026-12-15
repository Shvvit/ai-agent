from __future__ import annotations

import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path


class BackupError(RuntimeError):
    pass


def _readonly_uri(path: Path) -> str:
    """Build a correctly escaped SQLite file URI for paths containing URI syntax."""
    return f"{path.as_uri()}?mode=ro"


def _integrity_check(path: Path) -> None:
    try:
        with closing(sqlite3.connect(_readonly_uri(path), uri=True, timeout=10)) as db:
            result = db.execute("PRAGMA integrity_check").fetchone()
    except sqlite3.Error as exc:
        raise BackupError(f"Nie można zweryfikować bazy: {exc}") from exc
    if not result or result[0] != "ok":
        raise BackupError("Kontrola integralności SQLite nie powiodła się.")


def create_backup(database: str | Path, destination: str | Path) -> Path:
    """Create a consistent SQLite snapshot and atomically publish it at destination."""
    source = Path(database).expanduser().resolve(strict=True)
    target = Path(destination).expanduser().resolve()
    if source == target:
        raise ValueError("Kopia zapasowa nie może nadpisać aktywnej bazy.")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        with closing(sqlite3.connect(_readonly_uri(source), uri=True, timeout=10)) as src:
            with closing(sqlite3.connect(temporary, timeout=10)) as dst:
                src.backup(dst)
                check = dst.execute("PRAGMA integrity_check").fetchone()
                if not check or check[0] != "ok":
                    raise BackupError("Utworzona kopia nie przeszła integrity_check.")
                dst.commit()
        os.replace(temporary, target)
        return target
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def restore_backup(backup: str | Path, database: str | Path) -> Path:
    """Validate a backup, then atomically replace the database file.

    Caller must stop all Astra processes before restore. Existing DB sidecar files are
    intentionally not manipulated; restoring while SQLite is active is unsupported.
    """
    source = Path(backup).expanduser().resolve(strict=True)
    target = Path(database).expanduser().resolve()
    if source == target:
        raise ValueError("Źródło i cel przywracania muszą być różne.")
    _integrity_check(source)
    # SQLite sidecars indicate that the target may still be open or may contain
    # uncheckpointed state. Never replace the main DB while these files exist.
    sidecars = [Path(f"{target}{suffix}") for suffix in ("-wal", "-shm", "-journal")]
    present = [sidecar.name for sidecar in sidecars if sidecar.exists()]
    if present:
        raise BackupError(
            "Przywracanie zablokowane: wykryto pliki SQLite sidecar "
            + ", ".join(present)
            + ". Zatrzymaj wszystkie procesy Astra i sprawdź bazę przed ponowieniem."
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=f".{target.name}.restore.", suffix=".tmp", dir=target.parent)
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        with closing(sqlite3.connect(_readonly_uri(source), uri=True, timeout=10)) as src:
            with closing(sqlite3.connect(temporary, timeout=10)) as dst:
                src.backup(dst)
                dst.commit()
        _integrity_check(temporary)
        os.replace(temporary, target)
        return target
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
