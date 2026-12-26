from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import uuid
from pathlib import Path


class AgentRunStore:
    """Bounded local persistence for specialist orchestration; never contacts a network."""

    MAX_TASK_BYTES = 256 * 1024
    MAX_STEP_BYTES = 1024 * 1024
    MAX_RUNS = 500
    MAX_ACTIVE_RUNS = 16

    def __init__(self, database: str | Path) -> None:
        self.database = Path(database).expanduser()
        if not self.database.is_absolute():
            raise ValueError("Agent run database path must be absolute.")
        if self.database.is_symlink():
            raise ValueError("Agent run database must not be a symlink.")
        self.database.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.database, timeout=5.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=5000")
        return connection

    def _initialize(self) -> None:
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS agent_orchestration_runs(
                    id TEXT PRIMARY KEY,
                    mode TEXT NOT NULL CHECK(mode IN ('sequential','parallel')),
                    status TEXT NOT NULL CHECK(status IN ('running','succeeded','failed')),
                    task TEXT NOT NULL,
                    task_sha256 TEXT NOT NULL,
                    task_bytes INTEGER NOT NULL CHECK(task_bytes BETWEEN 1 AND 262144),
                    roles_json TEXT NOT NULL,
                    error_code TEXT,
                    output TEXT,
                    output_bytes INTEGER NOT NULL DEFAULT 0 CHECK(output_bytes>=0),
                    lease_until TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX IF NOT EXISTS agent_orchestration_runs_created_idx
                    ON agent_orchestration_runs(created_at DESC);
                CREATE INDEX IF NOT EXISTS agent_orchestration_runs_status_idx
                    ON agent_orchestration_runs(status,updated_at);
                CREATE TABLE IF NOT EXISTS agent_orchestration_steps(
                    run_id TEXT NOT NULL REFERENCES agent_orchestration_runs(id) ON DELETE CASCADE,
                    ordinal INTEGER NOT NULL CHECK(ordinal BETWEEN 0 AND 2),
                    agent_key TEXT NOT NULL,
                    agent_name TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('queued','running','succeeded','failed')),
                    output TEXT,
                    output_bytes INTEGER NOT NULL DEFAULT 0 CHECK(output_bytes>=0),
                    PRIMARY KEY(run_id,ordinal),
                    UNIQUE(run_id,agent_key)
                );
            """)
            columns = {row["name"] for row in db.execute("PRAGMA table_info(agent_orchestration_runs)")}
            if "lease_until" not in columns:
                db.execute("ALTER TABLE agent_orchestration_runs ADD COLUMN lease_until TEXT")
        if os.name == "posix":
            try:
                self.database.chmod(0o600)
            except OSError:
                pass

    @staticmethod
    def _task_details(task: str) -> tuple[str, int]:
        if not isinstance(task, str) or not task.strip():
            raise ValueError("Orchestration task must not be empty.")
        try:
            encoded = task.strip().encode("utf-8")
        except UnicodeEncodeError:
            raise ValueError("Orchestration task contains invalid Unicode.") from None
        if not 1 <= len(encoded) <= AgentRunStore.MAX_TASK_BYTES:
            raise ValueError("Orchestration task exceeds the 256 KiB limit.")
        return task.strip(), len(encoded)

    def start_run(self, task: str, roles: tuple[str, ...], mode: str,
                  agent_names: tuple[str, ...]) -> str:
        task, task_bytes = self._task_details(task)
        if mode not in {"sequential", "parallel"}:
            raise ValueError("Invalid orchestration mode.")
        if (not isinstance(roles, tuple) or not 1 <= len(roles) <= 3
                or len(set(roles)) != len(roles)
                or any(not isinstance(key, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{1,63}", key) for key in roles)):
            raise ValueError("Invalid orchestration roles.")
        if (not isinstance(agent_names, tuple) or len(agent_names) != len(roles)
                or any(not isinstance(name, str) or not name.strip() or len(name) > 80 for name in agent_names)):
            raise ValueError("Invalid orchestration agent names.")
        run_id = str(uuid.uuid4())
        roles_json = json.dumps(list(roles), separators=(",", ":"), ensure_ascii=True)
        with self._connect() as db:
            # Serialize admission checks across processes so concurrent callers
            # cannot exceed the active-run bound.
            db.execute("BEGIN IMMEDIATE")
            expired_runs = db.execute(
                """SELECT id FROM agent_orchestration_runs
                   WHERE status='running' AND (lease_until IS NULL OR lease_until<=datetime('now'))"""
            ).fetchall()
            if expired_runs:
                db.execute(
                    """UPDATE agent_orchestration_steps SET status='failed'
                       WHERE status='running' AND run_id IN (
                           SELECT id FROM agent_orchestration_runs
                           WHERE status='running' AND (lease_until IS NULL OR lease_until<=datetime('now'))
                       )"""
                )
                db.execute(
                    """UPDATE agent_orchestration_runs
                       SET status='failed',error_code='lease_expired',lease_until=NULL,updated_at=CURRENT_TIMESTAMP
                       WHERE status='running' AND (lease_until IS NULL OR lease_until<=datetime('now'))"""
                )
            active_runs = db.execute(
                """SELECT COUNT(*) FROM agent_orchestration_runs
                   WHERE status='running' AND lease_until>datetime('now')"""
            ).fetchone()[0]
            if active_runs >= self.MAX_ACTIVE_RUNS:
                raise ValueError("Active orchestration run limit reached.")
            db.execute(
                """INSERT INTO agent_orchestration_runs
                   (id,mode,status,task,task_sha256,task_bytes,roles_json,lease_until)
                   VALUES(?,?,'running',?,?,?,?,datetime('now','+1 hour'))""",
                (run_id, mode, task, hashlib.sha256(task.encode("utf-8")).hexdigest(), task_bytes, roles_json),
            )
            db.executemany(
                """INSERT INTO agent_orchestration_steps
                   (run_id,ordinal,agent_key,agent_name,status)
                   VALUES(?,?,?,?, 'queued')""",
                [(run_id, index, key, name) for index, (key, name) in enumerate(zip(roles, agent_names))],
            )
            db.execute(
                """DELETE FROM agent_orchestration_runs
                   WHERE id IN (
                     SELECT id FROM agent_orchestration_runs
                     WHERE status!='running'
                     ORDER BY created_at DESC,id DESC
                     LIMIT -1 OFFSET ?
                   )""",
                (self.MAX_RUNS,),
            )
        return run_id

    def heartbeat_run(self, run_id: str) -> None:
        """Extend the active run lease; expired or terminal runs cannot be revived."""
        with self._connect() as db:
            changed = db.execute(
                """UPDATE agent_orchestration_runs
                   SET lease_until=datetime('now','+1 hour'),updated_at=CURRENT_TIMESTAMP
                   WHERE id=? AND status='running'""",
                (run_id,),
            ).rowcount
            if changed != 1:
                raise ValueError("Orchestration run is not active.")

    def start_step(self, run_id: str, agent_key: str) -> None:
        """Mark one queued specialist as active and renew the run lease."""
        with self._connect() as db:
            changed = db.execute(
                """UPDATE agent_orchestration_steps SET status='running'
                   WHERE run_id=? AND agent_key=? AND status='queued'""",
                (run_id, agent_key),
            ).rowcount
            if changed != 1:
                raise ValueError("Orchestration step is not queued.")
            renewed = db.execute(
                """UPDATE agent_orchestration_runs
                   SET lease_until=datetime('now','+1 hour'),updated_at=CURRENT_TIMESTAMP
                   WHERE id=? AND status='running'""",
                (run_id,),
            ).rowcount
            if renewed != 1:
                raise ValueError("Orchestration run is not active.")

    def finish_step(self, run_id: str, agent_key: str, output: str) -> None:
        """Persist a bounded completed step before another role starts."""
        if not isinstance(output, str):
            raise ValueError("Invalid orchestration step output.")
        try:
            encoded = output.encode("utf-8")
        except UnicodeEncodeError:
            raise ValueError("Orchestration step contains invalid Unicode.") from None
        if len(encoded) > self.MAX_STEP_BYTES:
            raise ValueError("Orchestration step exceeds the persistence limit.")
        with self._connect() as db:
            changed = db.execute(
                """UPDATE agent_orchestration_steps
                   SET status='succeeded',output=?,output_bytes=?
                   WHERE run_id=? AND agent_key=? AND status='running'""",
                (output, len(encoded), run_id, agent_key),
            ).rowcount
            if changed != 1:
                raise ValueError("Orchestration step is not active.")
            renewed = db.execute(
                """UPDATE agent_orchestration_runs
                   SET lease_until=datetime('now','+1 hour'),updated_at=CURRENT_TIMESTAMP
                   WHERE id=? AND status='running'""",
                (run_id,),
            ).rowcount
            if renewed != 1:
                raise ValueError("Orchestration run is not active.")

    def finish_run(self, run_id: str, outputs: tuple[str, ...], rendered: str) -> None:
        if not isinstance(outputs, tuple) or not all(isinstance(item, str) for item in outputs):
            raise ValueError("Invalid orchestration outputs.")
        if not isinstance(rendered, str):
            raise ValueError("Invalid orchestration result.")
        encoded = rendered.encode("utf-8")
        if len(encoded) > 3 * self.MAX_STEP_BYTES + 4096:
            raise ValueError("Orchestration result exceeds the persistence limit.")
        for item in outputs:
            if len(item.encode("utf-8")) > self.MAX_STEP_BYTES:
                raise ValueError("Orchestration step exceeds the persistence limit.")
        with self._connect() as db:
            rows = db.execute(
                "SELECT ordinal FROM agent_orchestration_steps WHERE run_id=? ORDER BY ordinal",
                (run_id,),
            ).fetchall()
            if len(rows) != len(outputs):
                raise ValueError("Orchestration step count mismatch.")
            for index, output in enumerate(outputs):
                db.execute(
                    """UPDATE agent_orchestration_steps
                       SET status='succeeded',output=?,output_bytes=?
                       WHERE run_id=? AND ordinal=?""",
                    (output, len(output.encode("utf-8")), run_id, index),
                )
            changed = db.execute(
                """UPDATE agent_orchestration_runs
                   SET status='succeeded',error_code=NULL,output=?,output_bytes=?,lease_until=NULL,updated_at=CURRENT_TIMESTAMP
                   WHERE id=? AND status='running'""",
                (rendered, len(encoded), run_id),
            ).rowcount
            if changed != 1:
                raise ValueError("Orchestration run is not active.")

    def fail_run(self, run_id: str, error_code: str) -> None:
        safe_code = re.sub(r"[^a-zA-Z0-9_.-]", "_", str(error_code))[:80] or "orchestration_failed"
        with self._connect() as db:
            db.execute(
                """UPDATE agent_orchestration_steps SET status='failed'
                   WHERE run_id=? AND status='running'""",
                (run_id,),
            )
            db.execute(
                """UPDATE agent_orchestration_runs
                   SET status='failed',error_code=?,lease_until=NULL,updated_at=CURRENT_TIMESTAMP
                   WHERE id=? AND status='running'""",
                (safe_code, run_id),
            )

    def prepare_resume(self, run_id: str) -> dict:
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM agent_orchestration_runs WHERE id=?",
                (run_id,),
            ).fetchone()
            if row is None:
                raise KeyError("Orchestration run not found.")
            if row["status"] == "succeeded":
                raise ValueError("Orchestration run has already succeeded.")
            if row["status"] == "running":
                lease = db.execute(
                    "SELECT (lease_until IS NULL OR lease_until<=datetime('now')) AS expired FROM agent_orchestration_runs WHERE id=?",
                    (run_id,),
                ).fetchone()
                if not lease or not lease["expired"]:
                    raise ValueError("Orchestration run is still active; retry after its one-hour lease expires.")
            active_runs = db.execute(
                """SELECT COUNT(*) FROM agent_orchestration_runs
                   WHERE id!=? AND status='running' AND lease_until>datetime('now')""",
                (run_id,),
            ).fetchone()[0]
            if active_runs >= self.MAX_ACTIVE_RUNS:
                raise ValueError("Active orchestration run limit reached.")
            steps = db.execute(
                "SELECT * FROM agent_orchestration_steps WHERE run_id=? ORDER BY ordinal",
                (run_id,),
            ).fetchall()
            changed = db.execute(
                """UPDATE agent_orchestration_runs
                   SET status='running',error_code=NULL,output=NULL,output_bytes=0,
                       lease_until=datetime('now','+1 hour'),updated_at=CURRENT_TIMESTAMP
                   WHERE id=? AND (status='failed' OR (status='running' AND (lease_until IS NULL OR lease_until<=datetime('now'))))""",
                (run_id,),
            ).rowcount
            if changed != 1:
                raise ValueError("Orchestration run is already being resumed.")
            db.execute(
                """UPDATE agent_orchestration_steps
                   SET status='queued',output=NULL,output_bytes=0
                   WHERE run_id=? AND status!='succeeded'""",
                (run_id,),
            )
        return {
            "id": row["id"],
            "mode": row["mode"],
            "task": row["task"],
            "roles": tuple(json.loads(row["roles_json"])),
            "steps": tuple(dict(step) for step in steps),
        }

    def get_run(self, run_id: str) -> dict:
        with self._connect() as db:
            row = db.execute(
                "SELECT id,mode,status,task_sha256,task_bytes,roles_json,error_code,output_bytes,created_at,updated_at FROM agent_orchestration_runs WHERE id=?",
                (run_id,),
            ).fetchone()
            if row is None:
                raise KeyError("Orchestration run not found.")
            steps = db.execute(
                "SELECT ordinal,agent_key,agent_name,status,output_bytes FROM agent_orchestration_steps WHERE run_id=? ORDER BY ordinal",
                (run_id,),
            ).fetchall()
        result = dict(row)
        result["roles"] = json.loads(result.pop("roles_json"))
        result["steps"] = [dict(step) for step in steps]
        return result

    def list_runs(self, limit: int = 20) -> tuple[dict, ...]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("Run list limit must be between 1 and 100.")
        with self._connect() as db:
            rows = db.execute(
                """SELECT id,mode,status,task_sha256,task_bytes,roles_json,error_code,
                          output_bytes,created_at,updated_at
                   FROM agent_orchestration_runs ORDER BY created_at DESC,id DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        results = []
        for row in rows:
            item = dict(row)
            item["roles"] = json.loads(item.pop("roles_json"))
            results.append(item)
        return tuple(results)
