from __future__ import annotations

import json
from contextlib import contextmanager
import sqlite3
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal


TaskStatus = Literal["queued", "running", "paused", "succeeded", "failed", "cancelled"]

_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "queued": {"running", "cancelled"},
    "running": {"paused", "succeeded", "failed", "cancelled"},
    "paused": {"queued", "cancelled"},
    "failed": {"queued"},
    "succeeded": set(),
    "cancelled": set(),
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class TaskRecord:
    id: str
    title: str
    status: TaskStatus
    created_at: str
    updated_at: str
    payload: dict[str, Any]
    result: dict[str, Any] | None
    error: str | None
    attempts: int


class InvalidTaskTransition(ValueError):
    """Raised when a task status transition is not allowed."""


class TaskStore:
    """SQLite task store with restart recovery and atomic worker claiming."""

    def __init__(self, database_path: str | Path = "data/astra.db") -> None:
        requested_path = Path(database_path).expanduser()
        if requested_path.is_symlink():
            raise ValueError("Ścieżka bazy zadań nie może być dowiązaniem symbolicznym.")
        self.database_path = requested_path.resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._initialize()

    @contextmanager
    def _connection(self):
        connection = sqlite3.connect(
            self.database_path, timeout=10, isolation_level="IMMEDIATE"
        )
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA busy_timeout = 10000")
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._lock, self._connection() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("PRAGMA synchronous = NORMAL")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (
                        status IN ('queued', 'running', 'paused',
                                   'succeeded', 'failed', 'cancelled')
                    ),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    result_json TEXT,
                    error TEXT,
                    attempts INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_tasks_status_updated "
                "ON tasks(status, updated_at)"
            )

    @staticmethod
    def _decode(row: sqlite3.Row | None) -> TaskRecord | None:
        if row is None:
            return None
        return TaskRecord(
            id=row["id"],
            title=row["title"],
            status=row["status"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            payload=json.loads(row["payload_json"]),
            result=json.loads(row["result_json"]) if row["result_json"] else None,
            error=row["error"],
            attempts=row["attempts"],
        )

    def create_task(
        self,
        title: str,
        *,
        payload: dict[str, Any] | None = None,
        task_id: str | None = None,
    ) -> TaskRecord:
        title = title.strip() if isinstance(title, str) else ""
        if not title:
            raise ValueError("Tytuł zadania nie może być pusty.")
        if payload is not None and not isinstance(payload, dict):
            raise TypeError("payload musi być obiektem słownika.")
        identifier = task_id or str(uuid.uuid4())
        now = _utc_now()
        payload_json = json.dumps(payload or {}, ensure_ascii=False)
        with self._lock, self._connection() as connection:
            connection.execute(
                """
                INSERT INTO tasks (
                    id, title, status, created_at, updated_at, payload_json
                ) VALUES (?, ?, 'queued', ?, ?, ?)
                """,
                (identifier, title, now, now, payload_json),
            )
        record = self.get_task(identifier)
        assert record is not None
        return record

    def get_task(self, task_id: str) -> TaskRecord | None:
        with self._lock, self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
        return self._decode(row)

    def list_tasks(
        self, *, status: TaskStatus | None = None, limit: int = 100
    ) -> list[TaskRecord]:
        if not 1 <= limit <= 1000:
            raise ValueError("limit musi mieścić się w zakresie 1–1000.")
        if status is not None and status not in _ALLOWED_TRANSITIONS:
            raise ValueError(f"Nieznany status zadania: {status}")
        query = "SELECT * FROM tasks"
        parameters: tuple[Any, ...] = ()
        if status is not None:
            query += " WHERE status = ?"
            parameters = (status,)
        query += " ORDER BY created_at ASC, id ASC LIMIT ?"
        parameters += (limit,)
        with self._lock, self._connection() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [record for row in rows if (record := self._decode(row)) is not None]

    def transition(
        self,
        task_id: str,
        new_status: TaskStatus,
        *,
        result: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> TaskRecord:
        if new_status not in _ALLOWED_TRANSITIONS:
            raise ValueError(f"Nieznany status zadania: {new_status}")
        if result is not None and not isinstance(result, dict):
            raise TypeError("result musi być obiektem słownika.")
        with self._lock, self._connection() as connection:
            row = connection.execute(
                "SELECT status, attempts FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
            if row is None:
                raise KeyError(f"Nie znaleziono zadania: {task_id}")
            current = row["status"]
            if new_status not in _ALLOWED_TRANSITIONS[current]:
                raise InvalidTaskTransition(
                    f"Nie można zmienić statusu zadania z {current} na {new_status}."
                )
            attempts = row["attempts"] + (1 if new_status == "running" else 0)
            connection.execute(
                """
                UPDATE tasks
                SET status = ?, updated_at = ?, result_json = ?, error = ?,
                    attempts = ?
                WHERE id = ?
                """,
                (
                    new_status,
                    _utc_now(),
                    json.dumps(result, ensure_ascii=False) if result is not None else None,
                    error,
                    attempts,
                    task_id,
                ),
            )
        record = self.get_task(task_id)
        assert record is not None
        return record

    def claim_next(self) -> TaskRecord | None:
        """Atomically claim the oldest queued task for exactly one worker."""
        with self._lock, self._connection() as connection:
            row = connection.execute(
                """
                SELECT id FROM tasks
                WHERE status = 'queued'
                ORDER BY created_at ASC, id ASC
                LIMIT 1
                """
            ).fetchone()
            if row is None:
                return None
            task_id = row["id"]
            cursor = connection.execute(
                """
                UPDATE tasks
                SET status = 'running', updated_at = ?, attempts = attempts + 1,
                    error = NULL
                WHERE id = ? AND status = 'queued'
                """,
                (_utc_now(), task_id),
            )
            if cursor.rowcount != 1:
                return None
            claimed = connection.execute(
                "SELECT * FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
        return self._decode(claimed)

    def recover_interrupted_tasks(self) -> int:
        """Requeue tasks left running by a process crash; safe to call at startup."""
        with self._lock, self._connection() as connection:
            cursor = connection.execute(
                """
                UPDATE tasks
                SET status = 'queued', updated_at = ?,
                    error = 'Recovered after interrupted process shutdown'
                WHERE status = 'running'
                """,
                (_utc_now(),),
            )
            return cursor.rowcount
