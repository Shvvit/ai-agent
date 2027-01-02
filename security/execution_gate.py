from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


class ExecutionGateError(RuntimeError):
    """Stable, non-sensitive execution admission error."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(f"Execution gate blocked the operation ({code}).")


@dataclass(frozen=True, slots=True)
class ExecutionGateSnapshot:
    enabled: bool
    updated_at: str


class ExecutionGate:
    """Durable local admission switch shared by agents and scheduled jobs.

    The gate prevents new work from being admitted while paused. It deliberately
    does not attempt to terminate work that has already started.
    """

    def __init__(self, database_path: str | Path) -> None:
        if not isinstance(database_path, (str, Path)):
            raise TypeError("database_path musi być ścieżką.")
        requested_path = Path(database_path).expanduser()
        if requested_path.is_symlink():
            raise ExecutionGateError("gate_unavailable")
        self.database_path = requested_path.resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with self._connection() as db:
                db.execute(
                    """CREATE TABLE IF NOT EXISTS execution_gate (
                        singleton INTEGER PRIMARY KEY CHECK(singleton = 1),
                        enabled INTEGER NOT NULL CHECK(enabled IN (0, 1)),
                        updated_at TEXT NOT NULL
                    )"""
                )
                db.execute(
                    "INSERT OR IGNORE INTO execution_gate(singleton, enabled, updated_at) VALUES (1, 1, ?)",
                    (self._now(),),
                )
        except sqlite3.Error:
            raise ExecutionGateError("gate_unavailable") from None

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.database_path, timeout=2, isolation_level="IMMEDIATE")
        try:
            db.execute("PRAGMA busy_timeout=2000")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def snapshot(self) -> ExecutionGateSnapshot:
        try:
            with self._connection() as db:
                row = db.execute(
                    "SELECT enabled, updated_at FROM execution_gate WHERE singleton = 1"
                ).fetchone()
            if row is None or row[0] not in (0, 1) or not isinstance(row[1], str):
                raise ExecutionGateError("gate_unavailable")
            return ExecutionGateSnapshot(enabled=bool(row[0]), updated_at=row[1])
        except sqlite3.Error:
            raise ExecutionGateError("gate_unavailable") from None

    def set_enabled(self, enabled: bool) -> ExecutionGateSnapshot:
        if not isinstance(enabled, bool):
            raise TypeError("enabled musi być wartością bool.")
        try:
            with self._connection() as db:
                cursor = db.execute(
                    "UPDATE execution_gate SET enabled = ?, updated_at = ? WHERE singleton = 1",
                    (int(enabled), self._now()),
                )
                if cursor.rowcount != 1:
                    raise ExecutionGateError("gate_unavailable")
            return self.snapshot()
        except sqlite3.Error:
            raise ExecutionGateError("gate_unavailable") from None

    def require_enabled(self) -> None:
        if not self.snapshot().enabled:
            raise ExecutionGateError("execution_paused")
