from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any


class Store:
    """SQLite-backed task queue with atomic claims and recoverable leases."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=30000")
        try:
            yield db
        finally:
            db.close()

    def _init_db(self) -> None:
        with self.connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project TEXT NOT NULL,
                title TEXT NOT NULL,
                command_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'queued',
                attempts INTEGER NOT NULL DEFAULT 0,
                max_attempts INTEGER NOT NULL DEFAULT 3,
                timeout_seconds INTEGER NOT NULL DEFAULT 600,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                lease_owner TEXT,
                lease_until REAL,
                exit_code INTEGER,
                output TEXT,
                error TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_tasks_status_created
                ON tasks(status, created_at);
            CREATE TABLE IF NOT EXISTS engine_state (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS checkpoints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER NOT NULL REFERENCES tasks(id),
                phase TEXT NOT NULL,
                detail TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            INSERT OR IGNORE INTO engine_state(key, value) VALUES
                ('paused', 'false'),
                ('last_failure_hash', ''),
                ('same_failure_streak', '0');
            """)

    def add_task(
        self, project: str, title: str, command: list[str],
        max_attempts: int = 3, timeout_seconds: int = 600,
    ) -> int:
        if not project.strip() or not title.strip() or not command:
            raise ValueError("project, title i command są wymagane")
        if max_attempts < 1 or max_attempts > 10:
            raise ValueError("max_attempts musi być w zakresie 1..10")
        if timeout_seconds < 1 or timeout_seconds > 3600:
            raise ValueError("timeout_seconds musi być w zakresie 1..3600")
        with self.connect() as db:
            cur = db.execute(
                """INSERT INTO tasks(project,title,command_json,max_attempts,timeout_seconds)
                   VALUES(?,?,?,?,?)""",
                (project, title, json.dumps(command), max_attempts, timeout_seconds),
            )
            task_id = int(cur.lastrowid)
            self.checkpoint(db, task_id, "queued", "Zadanie dodane do kolejki")
            return task_id

    @staticmethod
    def checkpoint(db: sqlite3.Connection, task_id: int, phase: str, detail: str) -> None:
        db.execute(
            "INSERT INTO checkpoints(task_id,phase,detail) VALUES(?,?,?)",
            (task_id, phase, detail[:4000]),
        )

    def claim(self, worker_id: str, lease_seconds: int = 900) -> dict[str, Any] | None:
        import time
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            paused = db.execute(
                "SELECT value FROM engine_state WHERE key='paused'"
            ).fetchone()["value"] == "true"
            if paused:
                db.commit()
                return None

            # Recover expired workers. A crash never leaves a task locked forever.
            now = time.time()
            stale = db.execute(
                "SELECT id, attempts, max_attempts FROM tasks "
                "WHERE status='running' AND lease_until < ?", (now,)
            ).fetchall()
            for row in stale:
                status = "queued" if row["attempts"] < row["max_attempts"] else "failed"
                db.execute(
                    "UPDATE tasks SET status=?, lease_owner=NULL, lease_until=NULL, "
                    "error='Worker lease expired; recovered after interruption', "
                    "updated_at=CURRENT_TIMESTAMP WHERE id=?",
                    (status, row["id"]),
                )
                self.checkpoint(db, row["id"], "recovered", f"Expired lease; status={status}")

            row = db.execute(
                "SELECT * FROM tasks WHERE status='queued' ORDER BY id LIMIT 1"
            ).fetchone()
            if row is None:
                db.commit()
                return None
            db.execute(
                "UPDATE tasks SET status='running', attempts=attempts+1, lease_owner=?, "
                "lease_until=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (worker_id, now + lease_seconds, row["id"]),
            )
            self.checkpoint(db, row["id"], "started", f"Worker {worker_id} claimed task")
            claimed = dict(row)
            claimed["attempts"] = row["attempts"] + 1
            claimed["status"] = "running"
            db.commit()
            return claimed

    def finish(self, task_id: int, exit_code: int, output: str) -> None:
        with self.connect() as db:
            db.execute(
                "UPDATE tasks SET status='succeeded', exit_code=?, output=?, error=NULL, "
                "lease_owner=NULL, lease_until=NULL, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (exit_code, output[-12000:], task_id),
            )
            self.checkpoint(db, task_id, "succeeded", f"exit_code={exit_code}")
            db.execute("UPDATE engine_state SET value='' WHERE key='last_failure_hash'")
            db.execute("UPDATE engine_state SET value='0' WHERE key='same_failure_streak'")

    def fail(self, task: dict[str, Any], error: str, exit_code: int | None = None) -> None:
        import hashlib
        fingerprint = hashlib.sha256(error.encode("utf-8", "replace")).hexdigest()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            last = db.execute(
                "SELECT value FROM engine_state WHERE key='last_failure_hash'"
            ).fetchone()["value"]
            streak = int(db.execute(
                "SELECT value FROM engine_state WHERE key='same_failure_streak'"
            ).fetchone()["value"])
            streak = streak + 1 if last == fingerprint else 1
            db.execute("UPDATE engine_state SET value=? WHERE key='last_failure_hash'", (fingerprint,))
            db.execute("UPDATE engine_state SET value=? WHERE key='same_failure_streak'", (str(streak),))
            status = "queued" if task["attempts"] < task["max_attempts"] else "failed"
            if streak >= 3:
                db.execute("UPDATE engine_state SET value='true' WHERE key='paused'")
                status = "blocked"
            db.execute(
                "UPDATE tasks SET status=?, exit_code=?, error=?, lease_owner=NULL, "
                "lease_until=NULL, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (status, exit_code, error[-12000:], task["id"]),
            )
            self.checkpoint(db, task["id"], status, error[:1000])
            db.commit()

    def set_paused(self, paused: bool) -> None:
        with self.connect() as db:
            db.execute("UPDATE engine_state SET value=? WHERE key='paused'",
                       ("true" if paused else "false",))
            if not paused:
                # Explicit operator resume: retry circuit-breaker-blocked tasks from attempt 0.
                rows = db.execute("SELECT id FROM tasks WHERE status='blocked'").fetchall()
                db.execute("UPDATE tasks SET status='queued', attempts=0, error=NULL, "
                           "exit_code=NULL, updated_at=CURRENT_TIMESTAMP WHERE status='blocked'")
                for row in rows:
                    self.checkpoint(db, row['id'], 'manually_resumed',
                                    'Operator cleared circuit breaker after reviewing the failure')

    def list_tasks(self) -> list[dict[str, Any]]:
        with self.connect() as db:
            return [dict(row) for row in db.execute(
                "SELECT id,project,title,status,attempts,max_attempts,exit_code,error "
                "FROM tasks ORDER BY id DESC"
            ).fetchall()]

    def checkpoints(self, task_id: int) -> list[dict[str, Any]]:
        with self.connect() as db:
            return [dict(row) for row in db.execute(
                "SELECT phase,detail,created_at FROM checkpoints "
                "WHERE task_id=? ORDER BY id", (task_id,)
            ).fetchall()]
