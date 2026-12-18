from __future__ import annotations

import os
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tools.path_security import resolve_workspace_path


def _has_control(value: str) -> bool:
    return any(ord(char) < 32 or ord(char) == 127 for char in value)


class ProjectStore:
    """Local project registry with one isolated workspace directory per project."""

    def __init__(self, database_path: str | Path, *, workspace: str | Path) -> None:
        self.database_path = Path(database_path).expanduser().resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.workspace = Path(workspace).expanduser().resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self._connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=NORMAL")
            db.execute(
                """CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    workspace_path TEXT NOT NULL UNIQUE,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )"""
            )
            db.execute("CREATE INDEX IF NOT EXISTS idx_projects_updated ON projects(updated_at DESC)")

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.database_path, timeout=5, isolation_level="IMMEDIATE")
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=5000")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def create(self, name: str, description: str = "") -> dict[str, Any]:
        if not isinstance(name, str):
            raise TypeError("Nazwa projektu musi być tekstem.")
        name = name.strip()
        if not name or len(name) > 120 or _has_control(name):
            raise ValueError("Nazwa projektu musi mieć 1–120 znaków i nie może zawierać znaków sterujących.")
        if not isinstance(description, str) or len(description) > 2000 or _has_control(description):
            raise ValueError("Opis projektu musi być tekstem do 2000 znaków bez znaków sterujących.")

        identifier = str(uuid.uuid4())
        relative = f"projects/{identifier}"
        directory = resolve_workspace_path(self.workspace, relative)
        directory.parent.mkdir(parents=True, exist_ok=True)
        created = datetime.now(timezone.utc).isoformat()
        directory.mkdir(mode=0o700 if os.name == "posix" else 0o777, exist_ok=False)
        try:
            if os.name == "posix":
                directory.chmod(0o700)
            with self._lock, self._connection() as db:
                db.execute(
                    """INSERT INTO projects(id,name,description,workspace_path,created_at,updated_at)
                       VALUES(?,?,?,?,?,?)""",
                    (identifier, name, description.strip(), relative, created, created),
                )
        except Exception:
            directory.rmdir()
            raise
        return {
            "id": identifier, "name": name, "description": description.strip(),
            "workspace_path": relative, "created_at": created, "updated_at": created,
        }

    def list_projects(self, limit: int = 200) -> list[dict[str, Any]]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("Limit projektów musi należeć do zakresu 1–500.")
        with self._lock, self._connection() as db:
            rows = db.execute(
                "SELECT id,name,description,workspace_path,created_at,updated_at FROM projects ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]
