from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class Project:
    id: str
    name: str
    root: str
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class MemoryItem:
    id: str
    project_id: str
    kind: str
    content: str
    metadata: dict[str, Any]
    created_at: str
    expires_at: str | None = None


class WorkspaceStore:
    """Small SQLite store for project metadata and explicit project-scoped memory."""

    def __init__(self, database_path: str | Path = "data/astra.db") -> None:
        requested_path = Path(database_path).expanduser()
        if requested_path.is_symlink():
            raise ValueError("Ścieżka bazy workspace nie może być dowiązaniem symbolicznym.")
        self.path = requested_path.resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self._connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=NORMAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL,
                    root TEXT NOT NULL, created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE UNIQUE INDEX IF NOT EXISTS idx_projects_name ON projects(name);
                CREATE TABLE IF NOT EXISTS project_memory (
                    id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                    kind TEXT NOT NULL, content TEXT NOT NULL, metadata_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_memory_project_created
                    ON project_memory(project_id, created_at);
            """)
            columns = {row[1] for row in db.execute("PRAGMA table_info(project_memory)")}
            if "expires_at" not in columns:
                db.execute("ALTER TABLE project_memory ADD COLUMN expires_at TEXT")
            db.execute("CREATE INDEX IF NOT EXISTS idx_memory_expiry ON project_memory(expires_at)")

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level="IMMEDIATE")
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA busy_timeout=10000")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def create_project(self, name: str, root: str | Path) -> Project:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Nazwa projektu nie może być pusta.")
        resolved = Path(root).expanduser().resolve()
        if not resolved.exists() or not resolved.is_dir():
            raise ValueError("Katalog projektu musi istnieć.")
        project_id, now = str(uuid.uuid4()), _now()
        with self._lock, self._connection() as db:
            db.execute(
                "INSERT INTO projects VALUES (?, ?, ?, ?, ?)",
                (project_id, name.strip(), str(resolved), now, now),
            )
        return self.get_project(project_id)  # type: ignore[return-value]

    def get_project(self, project_id: str) -> Project | None:
        with self._lock, self._connection() as db:
            row = db.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
        return Project(**dict(row)) if row else None

    def list_projects(self, limit: int = 100) -> list[Project]:
        if not 1 <= limit <= 1000:
            raise ValueError("limit musi mieścić się w zakresie 1–1000.")
        with self._lock, self._connection() as db:
            rows = db.execute(
                "SELECT * FROM projects ORDER BY updated_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [Project(**dict(row)) for row in rows]

    def remember(
        self, project_id: str, content: str, *, kind: str = "note",
        metadata: dict[str, Any] | None = None,
        ttl_seconds: int | None = None,
    ) -> MemoryItem:
        if not isinstance(content, str) or not content.strip():
            raise ValueError("Treść pamięci nie może być pusta.")
        if not isinstance(kind, str) or not kind.strip():
            raise ValueError("Rodzaj pamięci nie może być pusty.")
        encoded = json.dumps(metadata or {}, ensure_ascii=False, allow_nan=False)
        if ttl_seconds is not None and (
            isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int)
            or not 1 <= ttl_seconds <= 315_360_000
        ):
            raise ValueError("ttl_seconds musi być liczbą całkowitą z zakresu 1–315360000 albo None.")
        identifier, now = str(uuid.uuid4()), _now()
        expires_at = (datetime.fromisoformat(now) + timedelta(seconds=ttl_seconds)).isoformat() if ttl_seconds is not None else None
        with self._lock, self._connection() as db:
            exists = db.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone()
            if exists is None:
                raise KeyError(f"Nie znaleziono projektu: {project_id}")
            db.execute(
                "INSERT INTO project_memory (id, project_id, kind, content, metadata_json, created_at, expires_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (identifier, project_id, kind.strip(), content.strip(), encoded, now, expires_at),
            )
        return MemoryItem(identifier, project_id, kind.strip(), content.strip(), metadata or {}, now, expires_at)

    def search_memory(self, project_id: str, query: str, limit: int = 20) -> list[MemoryItem]:
        if not isinstance(project_id, str) or not project_id.strip() or len(project_id) > 64:
            raise ValueError("Nieprawidłowy identyfikator projektu.")
        if not isinstance(query, str) or not query.strip() or len(query) > 256:
            raise ValueError("Zapytanie wyszukiwania jest puste lub przekracza 256 znaków.")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 200:
            raise ValueError("limit musi mieścić się w zakresie 1–200.")
        # Treat user text literally so LIKE metacharacters cannot broaden a query.
        escaped = query.strip().replace(chr(92), chr(92) * 2).replace("%", chr(92) + "%").replace("_", chr(92) + "_")
        needle = f"%{escaped}%"
        now = _now()
        with self._lock, self._connection() as db:
            db.execute("DELETE FROM project_memory WHERE project_id=? AND expires_at IS NOT NULL AND expires_at<=?", (project_id, now))
            rows = db.execute(
                """SELECT * FROM project_memory WHERE project_id=?
                   AND (expires_at IS NULL OR expires_at>?)
                   AND (content LIKE ? ESCAPE char(92) OR kind LIKE ? ESCAPE char(92))
                   ORDER BY created_at DESC LIMIT ?""",
                (project_id, now, needle, needle, limit),
            ).fetchall()
        return [
            MemoryItem(row["id"], row["project_id"], row["kind"], row["content"],
                       json.loads(row["metadata_json"]), row["created_at"], row["expires_at"])
            for row in rows
        ]

    def purge_expired_memory(self, *, project_id: str | None = None) -> int:
        """Permanently delete expired project memories; safe to call repeatedly."""
        now = _now()
        with self._lock, self._connection() as db:
            if project_id is None:
                cursor = db.execute("DELETE FROM project_memory WHERE expires_at IS NOT NULL AND expires_at<=?", (now,))
            else:
                cursor = db.execute("DELETE FROM project_memory WHERE project_id=? AND expires_at IS NOT NULL AND expires_at<=?", (project_id, now))
        return max(0, cursor.rowcount)

    def delete_memory(self, memory_id: str, *, project_id: str) -> bool:
        with self._lock, self._connection() as db:
            cursor = db.execute(
                "DELETE FROM project_memory WHERE id=? AND project_id=?",
                (memory_id, project_id),
            )
        return cursor.rowcount == 1
