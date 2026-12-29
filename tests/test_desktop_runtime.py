from __future__ import annotations

from contextlib import closing

import sqlite3
import threading

import pytest

from apps.desktop.runtime import DesktopRuntimeController
from automation.scheduler import PersistentScheduler
from automation.worker import SchedulerWorker
from core.module_runtime import ModuleLifecycle, ModuleRuntimeError
from security.audit import AuditLog


def _controller(tmp_path, *, worker=None, audit=None, worker_stop_timeout_seconds=10.0):
    audit = audit or AuditLog(tmp_path / "astra.db")
    worker = worker or SchedulerWorker(
        PersistentScheduler(tmp_path / "scheduler.db"), poll_seconds=0.2,
    )
    return DesktopRuntimeController(
        worker, audit, tmp_path, worker_stop_timeout_seconds=worker_stop_timeout_seconds,
    )


def test_desktop_runtime_starts_real_core_security_and_automation_services(tmp_path):
    controller = _controller(tmp_path)
    started = controller.start()
    assert started == ("core", "security", "automation")
    snapshot = {item.key: item for item in controller.runtime.snapshot()}
    assert snapshot["core"].lifecycle is ModuleLifecycle.RUNNING
    assert snapshot["security"].lifecycle is ModuleLifecycle.RUNNING
    assert snapshot["automation"].lifecycle is ModuleLifecycle.RUNNING
    assert controller.thread is not None and controller.thread.is_alive()
    assert controller.event_bus is not None
    assert (tmp_path / "astra.db").exists()
    assert controller.health()["healthy"] is True

    controller.stop()
    snapshot = {item.key: item for item in controller.runtime.snapshot()}
    assert all(item.lifecycle is ModuleLifecycle.STOPPED for item in snapshot.values() if item.key in {"core", "security", "automation"})
    assert controller.thread is None
    assert controller.event_bus is None
    valid, count, reason = controller.audit.verify()
    assert valid and count >= 2 and reason is None
    from storage.backup import create_backup
    backup = create_backup(tmp_path / "astra.db", tmp_path / "astra-backup.db")
    with closing(sqlite3.connect(backup)) as db, db:
        event_count = db.execute("SELECT COUNT(*) FROM event_journal").fetchone()[0]
    assert event_count >= 3


def test_desktop_runtime_fails_closed_when_audit_integrity_gate_fails(tmp_path, monkeypatch):
    audit = AuditLog(tmp_path / "astra.db")
    monkeypatch.setattr(audit, "verify", lambda: (False, 0, "private detail"))
    controller = _controller(tmp_path, audit=audit)
    with pytest.raises(ModuleRuntimeError) as error:
        controller.start()
    assert error.value.code == "start_failed"
    states = {item.key: item.lifecycle for item in controller.runtime.snapshot()}
    assert states["core"] is ModuleLifecycle.STOPPED
    assert states["security"] is ModuleLifecycle.FAILED
    assert states["automation"] is ModuleLifecycle.STOPPED
    assert controller.thread is None
    assert controller.event_bus is None


def test_desktop_runtime_does_not_close_dependencies_if_worker_times_out(tmp_path):
    release = threading.Event()

    class StuckWorker:
        event_bus = None

        def run_forever(self, stop_event):
            release.wait(2)

    controller = _controller(
        tmp_path, worker=StuckWorker(), worker_stop_timeout_seconds=0.01,
    )
    controller.start()
    with pytest.raises(ModuleRuntimeError) as error:
        controller.stop()
    assert error.value.code == "stop_failed"
    states = {item.key: item.lifecycle for item in controller.runtime.snapshot()}
    assert states["automation"] is ModuleLifecycle.RUNNING
    assert states["core"] is ModuleLifecycle.RUNNING
    assert states["security"] is ModuleLifecycle.RUNNING
    release.set()
    controller.stop()
    states = {item.key: item.lifecycle for item in controller.runtime.snapshot()}
    assert states["automation"] is ModuleLifecycle.STOPPED
    assert states["core"] is ModuleLifecycle.STOPPED
    assert states["security"] is ModuleLifecycle.STOPPED


def test_runtime_can_be_stopped_and_restarted_without_replacing_controller(tmp_path):
    controller = _controller(tmp_path)
    assert controller.start() == ("core", "security", "automation")
    first_bus = controller.event_bus
    controller.stop()
    assert controller.event_bus is None
    assert controller.start() == ("core", "security", "automation")
    assert controller.event_bus is not None
    assert controller.event_bus is not first_bus
    assert controller.thread is not None and controller.thread.is_alive()
    controller.stop()
    valid, count, reason = controller.audit.verify()
    assert valid and count >= 4 and reason is None


def test_desktop_stop_uses_runtime_orderly_shutdown(tmp_path):
    controller = _controller(tmp_path)
    controller.start()
    controller.stop()
    states = {item.key: item.lifecycle for item in controller.runtime.snapshot()}
    assert all(states[key] is ModuleLifecycle.STOPPED for key in ("core", "security", "automation"))
    assert controller.thread is None
    assert controller.event_bus is None



def test_desktop_runtime_health_exposes_shared_execution_gate_state(tmp_path):
    from agents.base import BaseAgent
    from core.engine import AgentEngine
    from security.execution_gate import ExecutionGate
    from storage.task_store import TaskStore

    database = tmp_path / "astra.db"
    gate = ExecutionGate(database)
    engine = AgentEngine(agent=BaseAgent(), task_store=TaskStore(database))
    worker = SchedulerWorker(PersistentScheduler(database), engine=engine, poll_seconds=0.2)
    controller = DesktopRuntimeController(
        worker, AuditLog(database), tmp_path,
    )

    assert controller.health()["execution_enabled"] is True
    gate.set_enabled(False)
    paused = controller.health()
    assert paused["execution_enabled"] is False
    assert paused["execution_gate_state"] == "paused"
