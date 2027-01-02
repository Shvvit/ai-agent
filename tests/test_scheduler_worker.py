from __future__ import annotations

from contextlib import closing

import sqlite3
from datetime import datetime, timedelta, timezone
from threading import Event

import pytest

from automation.scheduler import PersistentScheduler
from automation.worker import SchedulerWorker


def test_scheduler_reclaims_expired_lease_after_worker_crash(tmp_path):
    database = tmp_path / "jobs.db"
    scheduler = PersistentScheduler(database, lease_seconds=30)
    job_id = scheduler.add("task", 60, {"task": "make a file"}, run_immediately=True)

    # Simulate a worker that claimed the job and then died before finishing it.
    with closing(sqlite3.connect(database)) as db, db:
        db.execute(
            "UPDATE scheduled_jobs SET lease_until=?,attempts=1 WHERE id=?",
            ((datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat(), job_id),
        )

    calls = []
    assert scheduler.run_due({"task": lambda payload: calls.append(payload["task"])}) == 1
    assert calls == ["make a file"]
    row = scheduler.list()[0]
    assert row["lease_until"] is None
    assert row["attempts"] == 0
    assert row["last_error"] is None


def test_scheduler_does_not_claim_a_live_lease(tmp_path):
    database = tmp_path / "jobs.db"
    scheduler = PersistentScheduler(database, lease_seconds=60)
    job_id = scheduler.add("task", 60, run_immediately=True)
    with closing(sqlite3.connect(database)) as db, db:
        db.execute(
            "UPDATE scheduled_jobs SET lease_until=? WHERE id=?",
            ((datetime.now(timezone.utc) + timedelta(seconds=60)).isoformat(), job_id),
        )
    assert scheduler.run_due({"task": lambda _: pytest.fail("live lease was claimed")}) == 0


def test_scheduler_failure_uses_retry_backoff_and_releases_lease(tmp_path):
    scheduler = PersistentScheduler(tmp_path / "jobs.db")
    job_id = scheduler.add("task", 60, run_immediately=True)
    assert scheduler.run_due({"task": lambda _: (_ for _ in ()).throw(RuntimeError("transient"))}) == 0
    row = scheduler.list()[0]
    assert row["id"] == job_id
    assert row["lease_until"] is None
    assert row["attempts"] == 1
    assert "RuntimeError" in row["last_error"]
    assert "transient" not in row["last_error"]
    assert datetime.fromisoformat(row["next_run"]) > datetime.now(timezone.utc)


def test_scheduler_migrates_existing_database_schema(tmp_path):
    database = tmp_path / "legacy.db"
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("""CREATE TABLE scheduled_jobs(
            id TEXT PRIMARY KEY,name TEXT NOT NULL,interval_seconds INTEGER NOT NULL,
            payload_json TEXT NOT NULL,next_run TEXT NOT NULL,enabled INTEGER NOT NULL DEFAULT 1,
            last_error TEXT
        )""")
    scheduler = PersistentScheduler(database)
    with closing(sqlite3.connect(database)) as db, db:
        columns = {row[1] for row in db.execute("PRAGMA table_info(scheduled_jobs)")}
    assert {"lease_until", "attempts", "last_started"} <= columns
    assert scheduler.list() == []


def test_worker_runs_due_agent_task_with_existing_engine_contract(tmp_path):
    class FakeEngine:
        def __init__(self):
            self.tasks = []

        def run(self, task):
            self.tasks.append(task)
            return type("Result", (), {"success": True})()

    scheduler = PersistentScheduler(tmp_path / "worker.db")
    scheduler.add("agent_task", 60, {"task": "create landing page"}, run_immediately=True)
    engine = FakeEngine()
    worker = SchedulerWorker(scheduler, engine=engine)
    assert worker.run_once() == 1
    assert engine.tasks == ["create landing page"]


def test_worker_rejects_invalid_scheduled_payload(tmp_path):
    class FakeEngine:
        def run(self, task):
            pytest.fail("invalid payload must not reach engine")

    scheduler = PersistentScheduler(tmp_path / "worker.db")
    scheduler.add("agent_task", 60, {"task": 7}, run_immediately=True)
    worker = SchedulerWorker(scheduler, engine=FakeEngine())
    assert worker.run_once() == 0
    assert "ValueError" in scheduler.list()[0]["last_error"]


def test_worker_stops_cleanly_when_stop_requested(tmp_path):
    class FakeEngine:
        def run(self, task):
            return type("Result", (), {"success": True})()

    worker = SchedulerWorker(
        PersistentScheduler(tmp_path / "worker.db"),
        engine=FakeEngine(),
        poll_seconds=0.2,
    )
    stop = Event()
    stop.set()
    worker.run_forever(stop)


def test_disabling_job_does_not_release_active_worker_lease(tmp_path):
    database = tmp_path / "jobs.db"
    scheduler = PersistentScheduler(database, lease_seconds=60)
    job_id = scheduler.add("task", 60, run_immediately=True)
    with closing(sqlite3.connect(database)) as db, db:
        db.execute(
            "UPDATE scheduled_jobs SET lease_until=? WHERE id=?",
            ((datetime.now(timezone.utc) + timedelta(seconds=60)).isoformat(), job_id),
        )
    scheduler.set_enabled(job_id, False)
    row = scheduler.list()[0]
    assert row["enabled"] == 0
    assert row["lease_until"] is not None
    assert scheduler.run_due({"task": lambda _: pytest.fail("disabled job was claimed")}) == 0

def test_worker_background_thread_stops_after_signal(tmp_path):
    from threading import Thread

    stop = Event()
    worker = SchedulerWorker(
        PersistentScheduler(tmp_path / "threaded.db"),
        poll_seconds=0.2,
    )
    thread = Thread(target=worker.run_forever, args=(stop,), daemon=True)
    thread.start()
    stop.set()
    thread.join(timeout=2)
    assert not thread.is_alive()


def test_desktop_worker_executes_csv_automation_without_ai(tmp_path):
    from automation.recipes import CsvReportAutomation

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "sales.csv").write_text(chr(10).join(["status,amount", "paid,10", "pending,5"]) + chr(10), encoding="utf-8")
    scheduler = PersistentScheduler(tmp_path / "csv-worker.db")
    scheduler.add(
        "csv_report", 60,
        {"source_path": "sales.csv", "output_path": "reports/sales.md", "group_by": "status", "sum_columns": ["amount"]},
        run_immediately=True,
    )
    worker = SchedulerWorker(scheduler, csv_automation=CsvReportAutomation(workspace))
    assert worker.run_once() == 1
    report = (workspace / "reports" / "sales.md").read_text(encoding="utf-8")
    assert "paid" in report and "pending" in report


def test_worker_publishes_bounded_lifecycle_and_failure_events(tmp_path):
    from core.event_bus import EventBus

    class BrokenScheduler:
        def run_due(self, handlers, *, limit):
            raise RuntimeError("private database details")

    bus = EventBus(history_limit=8)
    worker = SchedulerWorker(BrokenScheduler(), poll_seconds=0.2, event_bus=bus)
    stop = Event()
    thread = __import__("threading").Thread(target=worker.run_forever, args=(stop,), daemon=True)
    thread.start()
    import time
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline and not bus.history(event_name="automation.worker.poll_failed"):
        time.sleep(0.01)
    stop.set()
    thread.join(timeout=2)
    names = [event.name for event in bus.history(limit=8)]
    assert "automation.worker.started" in names
    assert "automation.worker.poll_failed" in names
    assert "automation.worker.stopped" in names
    failed = next(event for event in bus.history(limit=8) if event.name == "automation.worker.poll_failed")
    assert failed.payload["error_type"] == "RuntimeError"
    assert "private database" not in repr(failed.payload)


def test_worker_survives_event_journal_publish_failure():
    class BrokenBus:
        def publish(self, name, payload):
            raise OSError("private journal path")

    class OneShotScheduler:
        def __init__(self):
            self.calls = 0

        def run_due(self, handlers, *, limit):
            self.calls += 1
            return 0

    scheduler = OneShotScheduler()
    worker = SchedulerWorker(scheduler, poll_seconds=0.2, event_bus=BrokenBus())
    stop = Event()
    thread = __import__("threading").Thread(target=worker.run_forever, args=(stop,), daemon=True)
    thread.start()
    import time
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline and scheduler.calls < 1:
        time.sleep(0.01)
    stop.set()
    thread.join(timeout=2)
    assert scheduler.calls >= 1
    assert not thread.is_alive()



def test_execution_gate_prevents_scheduler_claims_and_worker_execution(tmp_path):
    import sqlite3
    from security.execution_gate import ExecutionGate, ExecutionGateError

    database = tmp_path / "gated-worker.db"
    scheduler = PersistentScheduler(database)
    job_id = scheduler.add("task", 60, {"task": "do work"}, run_immediately=True)
    gate = ExecutionGate(database)
    gate.set_enabled(False)

    with pytest.raises(ExecutionGateError) as error:
        scheduler.run_due({"task": lambda _: pytest.fail("paused work must not execute")})
    assert error.value.code == "execution_paused"
    with closing(sqlite3.connect(database)) as db, db:
        row = db.execute(
            "SELECT attempts, lease_until FROM scheduled_jobs WHERE id = ?", (job_id,)
        ).fetchone()
    assert row == (0, None)

    gate.set_enabled(True)
    assert scheduler.run_due({"task": lambda _: None}) == 1



def test_scheduler_dead_letters_after_max_attempts_and_supports_operator_retry(tmp_path):
    scheduler = PersistentScheduler(tmp_path / "dead-letter.db")
    job_id = scheduler.add("poison", 60, run_immediately=True, max_attempts=2)
    fail = lambda _: (_ for _ in ()).throw(RuntimeError("private failure"))
    assert scheduler.run_due({"poison": fail}) == 0
    with closing(sqlite3.connect(scheduler.path)) as db, db:
        db.execute("UPDATE scheduled_jobs SET next_run=? WHERE id=?", ((datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat(), job_id))
    assert scheduler.run_due({"poison": fail}) == 0
    dead = scheduler.list_dead_letters()
    assert len(dead) == 1 and dead[0]["id"] == job_id
    assert dead[0]["enabled"] == 0 and dead[0]["attempts"] == 2
    assert dead[0]["lease_token"] is None
    with pytest.raises(ValueError):
        scheduler.set_enabled(job_id, True)
    scheduler.retry_job(job_id)
    row = scheduler.list()[0]
    assert row["enabled"] == 1 and row["attempts"] == 0
    assert row["dead_lettered_at"] is None
    assert scheduler.run_due({"poison": lambda _: None}) == 1


def test_scheduler_validates_max_attempts(tmp_path):
    scheduler = PersistentScheduler(tmp_path / "max-attempts.db")
    for value in (True, 0, 21, "3"):
        with pytest.raises(ValueError):
            scheduler.add("task", 60, max_attempts=value)



def test_worker_poll_failure_logs_only_sanitized_exception_type(tmp_path, caplog):
    import logging

    class BrokenScheduler:
        def run_due(self, handlers, *, limit):
            raise RuntimeError("private database URL and customer payload")

    worker = SchedulerWorker(BrokenScheduler(), poll_seconds=0.2)
    stop = Event()
    caplog.set_level(logging.ERROR, logger="astra.worker")
    thread = __import__("threading").Thread(target=worker.run_forever, args=(stop,), daemon=True)
    thread.start()
    import time
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline and "RuntimeError" not in caplog.text:
        time.sleep(0.01)
    stop.set()
    thread.join(timeout=2)

    assert not thread.is_alive()
    assert "RuntimeError" in caplog.text
    assert "private database URL" not in caplog.text
    assert "customer payload" not in caplog.text



def test_worker_purges_expired_project_memory_on_startup(tmp_path):
    import time
    from memory.manager import MemoryManager

    database = tmp_path / "memory-cleanup.db"
    scheduler = PersistentScheduler(database)
    memory = MemoryManager(database)
    root = tmp_path / "project"
    root.mkdir()
    project = memory.create_project("Cleanup", root)
    expired = memory.remember_project(project.id, "temporary client context", ttl_seconds=1)
    time.sleep(1.1)

    from core.event_bus import EventBus

    bus = EventBus(history_limit=8)
    worker = SchedulerWorker(scheduler, event_bus=bus)
    assert worker.run_once() == 0
    with closing(sqlite3.connect(database)) as db:
        remaining = db.execute(
            "SELECT COUNT(*) FROM project_memory WHERE id = ?", (expired.id,)
        ).fetchone()[0]
    assert remaining == 0
    events = bus.history(event_name="automation.memory.expired_purged")
    assert len(events) == 1
    assert events[0].payload == {"count": 1}


def test_worker_retries_failed_memory_cleanup_without_leaking_details(tmp_path, caplog):
    import logging
    import time

    scheduler = PersistentScheduler(tmp_path / "memory-cleanup-retry.db")
    from storage.workspace_store import WorkspaceStore

    worker = SchedulerWorker(scheduler, poll_seconds=0.2)
    worker._memory_store = WorkspaceStore(scheduler.path)

    def fail_cleanup():
        raise OSError("private database path and customer data")

    worker._memory_store.purge_expired_memory = fail_cleanup
    caplog.set_level(logging.WARNING, logger="astra.worker")
    assert worker.run_once() == 0
    assert "OSError" in caplog.text
    assert "private database path" not in caplog.text
    assert worker._next_memory_purge_at > time.monotonic()
