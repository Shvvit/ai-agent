from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from security.execution_gate import ExecutionGate
from typing import Callable


def _now() -> datetime:
    return datetime.now(timezone.utc)


class PersistentScheduler:
    """SQLite scheduler with renewable, token-fenced leases and at-least-once delivery.

    A worker crash leaves a lease that expires, after which another worker can retry.
    Lease tokens prevent an expired worker from overwriting a newer worker's result.
    Handlers must still be idempotent when they produce external side effects.
    """

    def __init__(self, path: str | Path = "data/astra.db", *, lease_seconds: int = 300) -> None:
        if not 30 <= lease_seconds <= 3600:
            raise ValueError("lease_seconds musi wynosić 30–3600.")
        requested_path = Path(path).expanduser()
        if requested_path.is_symlink():
            raise ValueError("Ścieżka bazy schedulera nie może być dowiązaniem symbolicznym.")
        self.path = requested_path.resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.execution_gate = ExecutionGate(self.path)
        self.lease_seconds = lease_seconds
        self.heartbeat_seconds = max(5, lease_seconds // 3)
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
                ("lease_token", "TEXT"),
                ("attempts", "INTEGER NOT NULL DEFAULT 0"),
                ("last_started", "TEXT"),
                ("max_attempts", "INTEGER NOT NULL DEFAULT 8"),
                ("dead_lettered_at", "TEXT"),
                ("dead_letter_reason", "TEXT"),
            ):
                if name not in columns:
                    db.execute(f"ALTER TABLE scheduled_jobs ADD COLUMN {name} {declaration}")
            db.execute("CREATE INDEX IF NOT EXISTS idx_scheduled_due ON scheduled_jobs(enabled,next_run)")

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA busy_timeout=10000")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def add(self, name: str, interval_seconds: int, payload: dict | None = None,
            *, run_immediately: bool = False, max_attempts: int = 8) -> str:
        if not isinstance(name, str) or not name.strip() or len(name) > 120:
            raise ValueError("Nazwa zadania musi mieć 1–120 znaków.")
        if isinstance(interval_seconds, bool) or not isinstance(interval_seconds, int) or not 60 <= interval_seconds <= 31_536_000:
            raise ValueError("Interwał musi być liczbą całkowitą z zakresu 60 s–1 rok.")
        if not isinstance(run_immediately, bool):
            raise ValueError("run_immediately musi być wartością bool.")
        if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or not 1 <= max_attempts <= 20:
            raise ValueError("max_attempts musi być liczbą całkowitą z zakresu 1–20.")
        if payload is not None and not isinstance(payload, dict):
            raise ValueError("payload musi być obiektem.")
        try:
            encoded = json.dumps(payload or {}, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("payload musi zawierać wyłącznie dane JSON bez NaN/Infinity.") from exc
        if len(encoded.encode("utf-8")) > 65_536:
            raise ValueError("payload zadania przekracza limit 64 KiB.")
        identifier = str(uuid.uuid4())
        due = _now() if run_immediately else _now() + timedelta(seconds=interval_seconds)
        with self._lock, self._connection() as db:
            db.execute(
                """INSERT INTO scheduled_jobs
                   (id,name,interval_seconds,payload_json,next_run,enabled,last_error,lease_until,lease_token,attempts,last_started,max_attempts,dead_lettered_at,dead_letter_reason)
                   VALUES (?,?,?,?,?,1,NULL,NULL,NULL,0,NULL,?,NULL,NULL)""",
                (identifier, name.strip(), interval_seconds, encoded, due.isoformat(), max_attempts),
            )
        return identifier

    def list(self) -> list[dict]:
        with self._lock, self._connection() as db:
            rows = db.execute("SELECT * FROM scheduled_jobs ORDER BY next_run").fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    def _validate_job_id(job_id: str) -> str:
        if not isinstance(job_id, str):
            raise ValueError("Id zadania musi być kanonicznym UUID.")
        try:
            parsed = uuid.UUID(job_id)
        except (ValueError, AttributeError) as exc:
            raise ValueError("Id zadania musi być kanonicznym UUID.") from exc
        if str(parsed) != job_id:
            raise ValueError("Id zadania musi być kanonicznym UUID.")
        return job_id

    def get_job(self, job_id: str) -> dict:
        job_id = self._validate_job_id(job_id)
        with self._lock, self._connection() as db:
            row = db.execute("SELECT * FROM scheduled_jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise KeyError(job_id)
        return dict(row)

    def reschedule(self, job_id: str, interval_seconds: int) -> dict:
        job_id = self._validate_job_id(job_id)
        if isinstance(interval_seconds, bool) or not isinstance(interval_seconds, int) or not 60 <= interval_seconds <= 31_536_000:
            raise ValueError("Interwał musi być liczbą całkowitą z zakresu 60 s–1 rok.")
        next_run = (_now() + timedelta(seconds=interval_seconds)).isoformat()
        with self._lock, self._connection() as db:
            cursor = db.execute(
                """UPDATE scheduled_jobs SET interval_seconds=?,next_run=?
                   WHERE id=? AND lease_token IS NULL AND dead_lettered_at IS NULL""",
                (interval_seconds, next_run, job_id),
            )
            if cursor.rowcount != 1:
                row = db.execute("SELECT id,lease_token,dead_lettered_at FROM scheduled_jobs WHERE id=?", (job_id,)).fetchone()
                if row is None:
                    raise KeyError(job_id)
                if row["lease_token"] is not None:
                    raise RuntimeError("Nie można zmienić harmonogramu aktywnie wykonywanego zadania.")
                if row["dead_lettered_at"] is not None:
                    raise ValueError("Zadanie dead-letter wymaga jawnego retry_job().")
                raise RuntimeError("Nie udało się zmienić harmonogramu zadania.")
            row = db.execute("SELECT * FROM scheduled_jobs WHERE id=?", (job_id,)).fetchone()
        return dict(row)

    def cancel_job(self, job_id: str) -> None:
        job_id = self._validate_job_id(job_id)
        with self._lock, self._connection() as db:
            row = db.execute("SELECT enabled,lease_token FROM scheduled_jobs WHERE id=?", (job_id,)).fetchone()
            if row is None:
                raise KeyError(job_id)
            if row["enabled"]:
                raise ValueError("Najpierw wstrzymaj zadanie poleceniem /job-pause.")
            if row["lease_token"] is not None:
                raise RuntimeError("Nie można usunąć zadania z aktywną dzierżawą.")
            db.execute("DELETE FROM scheduled_jobs WHERE id=?", (job_id,))

    def set_enabled(self, job_id: str, enabled: bool) -> None:
        job_id = self._validate_job_id(job_id)
        if not isinstance(enabled, bool):
            raise TypeError("enabled musi być wartością bool.")
        with self._lock, self._connection() as db:
            row = db.execute("SELECT dead_lettered_at FROM scheduled_jobs WHERE id=?", (job_id,)).fetchone()
            if row is None:
                raise KeyError(job_id)
            if enabled and row["dead_lettered_at"] is not None:
                raise ValueError("Zadanie dead-letter wymaga jawnego retry_job().")
            cur = db.execute("UPDATE scheduled_jobs SET enabled=? WHERE id=?", (int(enabled), job_id))
            if cur.rowcount != 1:
                raise KeyError(job_id)

    def list_dead_letters(self) -> list[dict]:
        with self._lock, self._connection() as db:
            rows = db.execute("SELECT * FROM scheduled_jobs WHERE dead_lettered_at IS NOT NULL ORDER BY dead_lettered_at").fetchall()
        return [dict(row) for row in rows]

    def retry_job(self, job_id: str) -> None:
        job_id = self._validate_job_id(job_id)
        now = _now().isoformat()
        with self._lock, self._connection() as db:
            cursor = db.execute(
                """UPDATE scheduled_jobs SET enabled=1,attempts=0,last_error=NULL,
                   dead_lettered_at=NULL,dead_letter_reason=NULL,next_run=?,lease_until=NULL,lease_token=NULL
                   WHERE id=? AND dead_lettered_at IS NOT NULL AND lease_token IS NULL""",
                (now, job_id),
            )
            if cursor.rowcount != 1:
                raise KeyError(job_id)

    def _renew_lease(self, job_id: str, token: str, stop: threading.Event) -> None:
        while not stop.wait(self.heartbeat_seconds):
            try:
                renewed_until = (_now() + timedelta(seconds=self.lease_seconds)).isoformat()
                with self._connection() as db:
                    cursor = db.execute(
                        "UPDATE scheduled_jobs SET lease_until=? WHERE id=? AND lease_token=?",
                        (renewed_until, job_id, token),
                    )
                if cursor.rowcount != 1:
                    return
            except sqlite3.Error:
                # A transient database lock is retried on the next heartbeat. If the
                # lease expires first, token fencing prevents stale completion writes.
                continue

    def run_due(self, handlers: dict[str, Callable[[dict], None]], *, limit: int = 10) -> int:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit musi być liczbą całkowitą z zakresu 1–100.")
        if not isinstance(handlers, dict):
            raise ValueError("handlers musi być mapą nazw na funkcje.")
        self.execution_gate.require_enabled()
        now_text = _now().isoformat()
        claimed = []
        with self._lock, self._connection() as db:
            rows = db.execute(
                """SELECT * FROM scheduled_jobs
                   WHERE enabled=1 AND dead_lettered_at IS NULL AND next_run<=?
                     AND (lease_until IS NULL OR lease_until<=?)
                   ORDER BY next_run LIMIT ?""",
                (now_text, now_text, limit),
            ).fetchall()
            for row in rows:
                handler = handlers.get(row["name"])
                if handler is None:
                    continue
                token = str(uuid.uuid4())
                lease_until = (_now() + timedelta(seconds=self.lease_seconds)).isoformat()
                cursor = db.execute(
                    """UPDATE scheduled_jobs
                       SET lease_until=?,lease_token=?,attempts=attempts+1,last_started=?
                       WHERE id=? AND enabled=1 AND next_run=?
                         AND (lease_until IS NULL OR lease_until<=?)""",
                    (lease_until, token, now_text, row["id"], row["next_run"], now_text),
                )
                if cursor.rowcount == 1:
                    claimed.append((row["name"], json.loads(row["payload_json"]),
                                    row["id"], row["interval_seconds"], int(row["attempts"]) + 1,
                                    int(row["max_attempts"]), token, handler))
        completed = 0
        for name, payload, job_id, interval_seconds, attempt, max_attempts, token, handler in claimed:
            stop = threading.Event()
            heartbeat = threading.Thread(
                target=self._renew_lease, args=(job_id, token, stop),
                name=f"astra-lease-{job_id[:8]}", daemon=True,
            )
            heartbeat.start()
            try:
                handler(payload)
            except Exception as exc:
                error = f"{type(exc).__name__}: handler failed; details omitted for credential safety"
                with self._lock, self._connection() as db:
                    if attempt >= max_attempts:
                        dead_at = _now().isoformat()
                        db.execute(
                            """UPDATE scheduled_jobs SET enabled=0,last_error=?,dead_lettered_at=?,
                               dead_letter_reason=?,lease_until=NULL,lease_token=NULL
                               WHERE id=? AND lease_token=?""",
                            (error, dead_at, error, job_id, token),
                        )
                    else:
                        retry_delay = min(3600, 30 * (2 ** min(attempt - 1, 7)))
                        next_run = (_now() + timedelta(seconds=retry_delay)).isoformat()
                        db.execute(
                            """UPDATE scheduled_jobs SET last_error=?,next_run=?,lease_until=NULL,lease_token=NULL
                               WHERE id=? AND lease_token=?""",
                            (error, next_run, job_id, token),
                        )
            else:
                next_run = (_now() + timedelta(seconds=interval_seconds)).isoformat()
                with self._lock, self._connection() as db:
                    cursor = db.execute(
                        """UPDATE scheduled_jobs SET last_error=NULL,next_run=?,lease_until=NULL,
                           lease_token=NULL,attempts=0 WHERE id=? AND lease_token=?""",
                        (next_run, job_id, token),
                    )
                if cursor.rowcount == 1:
                    completed += 1
            finally:
                stop.set()
                heartbeat.join(timeout=min(2, self.heartbeat_seconds))
        return completed
