from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable


def _now() -> datetime:
    return datetime.now(timezone.utc)


class PersistentScheduler:
    """SQLite scheduler with cross-process leases and crash recovery.

    Jobs are at-least-once: a worker crash may cause a retry after the lease expires.
    Handlers should therefore be idempotent when they produce external side effects.
    """

    def __init__(self, path: str | Path = "data/astra.db", *, lease_seconds: int = 300) -> None:
        if not 30 <= lease_seconds <= 3600:
            raise ValueError("lease_seconds musi wynosić 30–3600.")
        self.path = Path(path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lease_seconds = lease_seconds
        self._lock = threading.RLock()
        with self._connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS scheduled_jobs(
                id TEXT PRIMARY KEY,name TEXT NOT NULL,interval_seconds INTEGER NOT NULL,
                payload_json TEXT NOT NULL,next_run TEXT NOT NULL,enabled INTEGER NOT NULL DEFAULT 1,
                last_error TEXT
            )""")
            columns = {row["name"] for row in db.execute("PRAGMA table_info(scheduled_jobs)")}
            for name, declaration in (
                ("lease_until", "TEXT"),
                ("attempts", "INTEGER NOT NULL DEFAULT 0"),
                ("last_started", "TEXT"),
            ):
                if name not in columns:
                    db.execute(f"ALTER TABLE scheduled_jobs ADD COLUMN {name} {declaration}")
            db.execute("CREATE INDEX IF NOT EXISTS idx_scheduled_due ON scheduled_jobs(enabled,next_run)")

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=10000")
        db.execute("BEGIN IMMEDIATE")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def add(self, name: str, interval_seconds: int, payload: dict | None = None,
            *, run_immediately: bool = False) -> str:
        if not isinstance(name, str) or not name.strip() or not 60 <= interval_seconds <= 31_536_000:
            raise ValueError("Nazwa jest wymagana, a interwał musi wynosić 60 s–1 rok.")
        if payload is not None and not isinstance(payload, dict):
            raise ValueError("payload musi być obiektem.")
        identifier = str(uuid.uuid4())
        due = _now() if run_immediately else _now() + timedelta(seconds=interval_seconds)
        encoded = json.dumps(payload or {}, ensure_ascii=False, allow_nan=False)
        with self._lock, self._connection() as db:
            db.execute(
                """INSERT INTO scheduled_jobs
                   (id,name,interval_seconds,payload_json,next_run,enabled,last_error,lease_until,attempts,last_started)
                   VALUES (?,?,?,?,?,1,NULL,NULL,0,NULL)""",
                (identifier, name.strip(), interval_seconds, encoded, due.isoformat()),
            )
        return identifier

    def list(self) -> list[dict]:
        with self._lock, self._connection() as db:
            rows = db.execute("SELECT * FROM scheduled_jobs ORDER BY next_run").fetchall()
        return [dict(row) for row in rows]

    def set_enabled(self, job_id: str, enabled: bool) -> None:
        with self._lock, self._connection() as db:
            cur = db.execute(
                "UPDATE scheduled_jobs SET enabled=? WHERE id=?",
                (int(bool(enabled)), job_id),
            )
            if cur.rowcount != 1:
                raise KeyError(job_id)

    def run_due(self, handlers: dict[str, Callable[[dict], None]], *, limit: int = 10) -> int:
        if not 1 <= limit <= 100:
            raise ValueError("limit musi wynosić 1–100.")
        now = _now()
        now_text = now.isoformat()
        lease_until = (now + timedelta(seconds=self.lease_seconds)).isoformat()
        claimed = []
        with self._lock, self._connection() as db:
            rows = db.execute(
                """SELECT * FROM scheduled_jobs
                   WHERE enabled=1 AND next_run<=?
                     AND (lease_until IS NULL OR lease_until<=?)
                   ORDER BY next_run LIMIT ?""",
                (now_text, now_text, limit),
            ).fetchall()
            for row in rows:
                handler = handlers.get(row["name"])
                if handler is None:
                    continue
                cursor = db.execute(
                    """UPDATE scheduled_jobs
                       SET lease_until=?,attempts=attempts+1,last_started=?
                       WHERE id=? AND enabled=1 AND next_run=?
                         AND (lease_until IS NULL OR lease_until<=?)""",
                    (lease_until, now_text, row["id"], row["next_run"], now_text),
                )
                if cursor.rowcount == 1:
                    claimed.append((row["name"], json.loads(row["payload_json"]),
                                    row["id"], row["interval_seconds"], int(row["attempts"]) + 1, handler))
        completed = 0
        for name, payload, job_id, interval_seconds, attempt, handler in claimed:
            try:
                handler(payload)
                completed += 1
            except Exception as exc:
                error = f"{type(exc).__name__}: handler failed; details omitted for credential safety"
                retry_delay = min(3600, 30 * (2 ** min(attempt - 1, 7)))
                next_run = (_now() + timedelta(seconds=retry_delay)).isoformat()
                with self._lock, self._connection() as db:
                    db.execute(
                        "UPDATE scheduled_jobs SET last_error=?,next_run=?,lease_until=NULL WHERE id=?",
                        (error, next_run, job_id),
                    )
            else:
                next_run = (_now() + timedelta(seconds=interval_seconds)).isoformat()
                with self._lock, self._connection() as db:
                    db.execute(
                        """UPDATE scheduled_jobs SET last_error=NULL,next_run=?,lease_until=NULL,attempts=0
                           WHERE id=?""",
                        (next_run, job_id),
                    )
        return completed
