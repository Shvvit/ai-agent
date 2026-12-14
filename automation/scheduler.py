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
    """Small polling scheduler. Call run_due() from the application loop."""

    def __init__(self,path: str | Path="data/astra.db") -> None:
        self.path=Path(path).expanduser().resolve()
        self.path.parent.mkdir(parents=True,exist_ok=True)
        self._lock=threading.RLock()
        with self._connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS scheduled_jobs(
                id TEXT PRIMARY KEY,name TEXT NOT NULL,interval_seconds INTEGER NOT NULL,
                payload_json TEXT NOT NULL,next_run TEXT NOT NULL,enabled INTEGER NOT NULL DEFAULT 1,
                last_error TEXT
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_scheduled_due ON scheduled_jobs(enabled,next_run)")

    @contextmanager
    def _connection(self):
        db=sqlite3.connect(self.path,timeout=10,isolation_level="IMMEDIATE")
        db.row_factory=sqlite3.Row
        db.execute("PRAGMA busy_timeout=10000")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def add(self,name: str,interval_seconds: int,payload: dict|None=None,*,run_immediately: bool=False)->str:
        if not name.strip() or not 60<=interval_seconds<=31_536_000:
            raise ValueError("Nazwa jest wymagana, a interwał musi wynosić 60 s–1 rok.")
        identifier=str(uuid.uuid4())
        due=_now() if run_immediately else _now()+timedelta(seconds=interval_seconds)
        with self._lock,self._connection() as db:
            db.execute("INSERT INTO scheduled_jobs VALUES (?,?,?,?,?,1,NULL)",
                       (identifier,name.strip(),interval_seconds,json.dumps(payload or {},ensure_ascii=False),due.isoformat()))
        return identifier

    def list(self)->list[dict]:
        with self._lock,self._connection() as db:
            rows=db.execute("SELECT * FROM scheduled_jobs ORDER BY next_run").fetchall()
        return [dict(r) for r in rows]

    def set_enabled(self,job_id: str,enabled: bool)->None:
        with self._lock,self._connection() as db:
            cur=db.execute("UPDATE scheduled_jobs SET enabled=? WHERE id=?",(int(bool(enabled)),job_id))
            if cur.rowcount!=1: raise KeyError(job_id)

    def run_due(self,handlers: dict[str,Callable[[dict],None]],*,limit: int=10)->int:
        if not 1<=limit<=100: raise ValueError("limit musi wynosić 1–100.")
        now=_now()
        with self._lock,self._connection() as db:
            rows=db.execute("SELECT * FROM scheduled_jobs WHERE enabled=1 AND next_run<=? ORDER BY next_run LIMIT ?",
                            (now.isoformat(),limit)).fetchall()
            claimed=[]
            for row in rows:
                handler=handlers.get(row["name"])
                if handler is None: continue
                next_run=(now+timedelta(seconds=row["interval_seconds"])).isoformat()
                db.execute("UPDATE scheduled_jobs SET next_run=? WHERE id=? AND next_run=?",
                           (next_run,row["id"],row["next_run"]))
                claimed.append((row["name"],json.loads(row["payload_json"]),row["id"],handler))
        completed=0
        for name,payload,job_id,handler in claimed:
            try:
                handler(payload)
                completed+=1
                error=None
            except Exception as exc:
                error=f"{type(exc).__name__}: {exc}"[:1000]
            with self._lock,self._connection() as db:
                db.execute("UPDATE scheduled_jobs SET last_error=? WHERE id=?",(error,job_id))
        return completed
