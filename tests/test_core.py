from __future__ import annotations

from contextlib import closing

import os
import pytest

from core.event_bus import EventBus


def test_publish_dispatches_to_matching_and_wildcard_subscribers():
    bus = EventBus()
    received = []
    bus.subscribe(lambda event: received.append(("all", event.name)))
    bus.subscribe(lambda event: received.append(("specific", event.name)), event_name="project.created")
    bus.subscribe(lambda event: received.append(("other", event.name)), event_name="project.deleted")
    result = bus.publish("project.created", {"project_id": "p-1"}, correlation_id="request-1")
    assert result.delivered == 2
    assert result.failed_subscriber_ids == ()
    assert received == [("all", "project.created"), ("specific", "project.created")]
    assert result.event.correlation_id == "request-1"


def test_payload_is_copied_and_immutable():
    bus = EventBus()
    source = {"nested": {"items": [1, 2]}}
    result = bus.publish("data.changed", source)
    source["nested"]["items"].append(3)
    assert result.event.payload["nested"]["items"] == (1, 2)
    with pytest.raises(TypeError):
        result.event.payload["new"] = "value"
    with pytest.raises(TypeError):
        result.event.payload["nested"]["other"] = "value"


def test_bad_subscriber_does_not_block_later_subscribers_or_leak_error():
    bus = EventBus()
    seen = []
    bad_id = bus.subscribe(lambda event: (_ for _ in ()).throw(RuntimeError("secret details")))
    bus.subscribe(lambda event: seen.append(event.name))
    result = bus.publish("system.ready", {})
    assert result.delivered == 1
    assert result.failed_subscriber_ids == (bad_id,)
    assert seen == ["system.ready"]


def test_unsubscribe_is_idempotent():
    bus = EventBus()
    subscriber = bus.subscribe(lambda event: None)
    assert bus.unsubscribe(subscriber) is True
    assert bus.unsubscribe(subscriber) is False


def test_history_is_bounded_and_can_be_filtered():
    bus = EventBus(history_limit=2)
    bus.publish("task.started", {"n": 1})
    bus.publish("task.finished", {"n": 2})
    bus.publish("task.started", {"n": 3})
    assert [event.payload["n"] for event in bus.history()] == [2, 3]
    assert [event.name for event in bus.history(event_name="task.started")] == ["task.started"]


def test_history_can_be_disabled():
    bus = EventBus(history_limit=0)
    bus.publish("task.started", {})
    assert bus.history() == ()


@pytest.mark.parametrize("name", ["", "A", "with spaces", "x" * 97, "bad/name"])
def test_invalid_event_names_are_rejected(name):
    with pytest.raises(ValueError):
        EventBus().publish(name, {})


@pytest.mark.parametrize("payload", [[], "text", {"x": float("nan")}, {"x": object()}, {1: "bad"}])
def test_invalid_payloads_are_rejected(payload):
    with pytest.raises(ValueError):
        EventBus().publish("event.valid", payload)


def test_payload_size_limit_is_enforced():
    bus = EventBus(max_payload_bytes=128)
    with pytest.raises(ValueError, match="limit"):
        bus.publish("event.large", {"data": "x" * 256})


def test_subscriber_and_history_limits_are_validated():
    with pytest.raises(ValueError):
        EventBus(max_subscribers=0)
    with pytest.raises(ValueError):
        EventBus(history_limit=4097)
    bus = EventBus(max_subscribers=1)
    bus.subscribe(lambda event: None)
    with pytest.raises(RuntimeError, match="limit"):
        bus.subscribe(lambda event: None)


def test_unsubscribe_and_history_validate_inputs():
    bus = EventBus()
    with pytest.raises(TypeError):
        bus.unsubscribe(None)
    with pytest.raises(ValueError):
        bus.history(limit=0)
    with pytest.raises(ValueError):
        bus.history(event_name="Bad Event")


def test_event_name_subscription_validation():
    with pytest.raises(ValueError):
        EventBus().subscribe(lambda event: None, event_name="../event")


def test_invalid_correlation_id_is_rejected():
    with pytest.raises(ValueError):
        EventBus().publish("event.valid", {}, correlation_id="bad\nvalue")


def test_agent_engine_validates_task_type_size_and_repair_budget(tmp_path):
    from core.engine import AgentEngine
    from storage.task_store import TaskStore

    store = TaskStore(tmp_path / "engine.db")
    with pytest.raises(ValueError, match="max_repair_attempts"):
        AgentEngine(task_store=store, max_repair_attempts=6)
    with pytest.raises(ValueError, match="max_repair_attempts"):
        AgentEngine(task_store=store, max_repair_attempts=True)
    engine = AgentEngine(task_store=store, max_repair_attempts=0)
    with pytest.raises(TypeError, match="tekst"):
        engine.run(None)
    with pytest.raises(ValueError, match="64 KiB"):
        engine.run("x" * 65_537)


def test_agent_engine_persists_sanitized_errors(tmp_path):
    from types import SimpleNamespace
    from core.engine import AgentEngine
    from storage.task_store import TaskStore

    class RecordingStore(TaskStore):
        def __init__(self):
            self.transitions = []

        def recover_interrupted_tasks(self):
            return 0

        def create_task(self, title):
            return SimpleNamespace(id="task-1")

        def transition(self, task_id, status, **kwargs):
            self.transitions.append((status, kwargs))
            return SimpleNamespace(id=task_id)

    class RecordingAudit:
        def append(self, event, details=None):
            return None

    store = RecordingStore()
    engine = AgentEngine(task_store=store, audit=RecordingAudit())
    def fail(_task):
        raise RuntimeError("secret token and /private/user/path")
    engine._execute = fail

    with pytest.raises(RuntimeError, match="secret token"):
        engine.run("Zrób test")
    failure = next(item for item in store.transitions if item[0] == "failed")
    assert failure[1]["error"] == "internal_error"
    assert "/private/user/path" not in failure[1]["error"]


def test_error_handler_maps_common_failures_to_sanitized_contracts():
    from core.error_handler import ErrorHandler
    from core.exceptions import DependencyUnavailableError, PermissionDeniedError

    handler = ErrorHandler()
    denied = handler.classify(PermissionDeniedError("secret token /private/path"))
    assert denied.code == "permission_denied"
    assert denied.retryable is False
    assert "secret token" not in denied.message
    dependency = handler.classify(DependencyUnavailableError("private endpoint and key"))
    assert dependency.code == "dependency_unavailable"
    assert dependency.retryable is True
    assert "private endpoint" not in dependency.message
    invalid = handler.classify(ValueError("customer input"))
    assert invalid.code == "invalid_input"
    assert "customer input" not in invalid.message
    missing = handler.classify(FileNotFoundError("/private/path"))
    assert missing.code == "not_found"
    assert "/private/path" not in missing.message


def test_error_handler_does_not_retry_unknown_internal_errors():
    from core.error_handler import ErrorHandler

    info = ErrorHandler.classify(RuntimeError("database password"))
    assert info.code == "internal_error"
    assert info.retryable is False
    assert "database password" not in info.message


def test_error_handler_rejects_non_exception():
    from core.error_handler import ErrorHandler

    with pytest.raises(TypeError):
        ErrorHandler.classify("not an exception")


def test_execution_context_nests_and_restores_correlation_scope():
    from core.context import ExecutionContext, bind_execution_context, get_execution_context

    outer = ExecutionContext(task_id="task-outer", metadata={"source": "cli"})
    inner = ExecutionContext(task_id="task-inner")
    assert get_execution_context() is None
    with bind_execution_context(outer):
        assert get_execution_context() is outer
        with bind_execution_context(inner):
            assert get_execution_context() is inner
        assert get_execution_context() is outer
    assert get_execution_context() is None


def test_execution_context_metadata_is_bounded_and_immutable():
    from core.context import ExecutionContext

    source = {"source": "cli"}
    context = ExecutionContext(metadata=source)
    source["source"] = "changed"
    assert context.metadata["source"] == "cli"
    with pytest.raises(TypeError):
        context.metadata["source"] = "changed"
    with pytest.raises(ValueError):
        ExecutionContext(metadata={"api_key": "do-not-store"})
    with pytest.raises(ValueError):
        ExecutionContext(metadata={"source": "x" * 513})


def test_event_bus_inherits_correlation_id_from_execution_context():
    from core.context import ExecutionContext, bind_execution_context
    from core.event_bus import EventBus

    context = ExecutionContext(task_id="task-123")
    with bind_execution_context(context):
        result = EventBus().publish("task.started", {})
    assert result.event.correlation_id == context.correlation_id


def test_sqlite_journal_survives_restart_and_keeps_bounded_history(tmp_path):
    path = tmp_path / "events.sqlite3"
    bus = EventBus(history_limit=2, journal_path=path)
    bus.publish("task.started", {"n": 1, "meta": {"tags": ["first"]}}, correlation_id="c1")
    bus.publish("task.finished", {"n": 2}, correlation_id="c2")
    bus.publish("task.started", {"n": 3, "meta": {"tags": ["retained"]}}, correlation_id="c3")
    bus.close()
    restored = EventBus(history_limit=2, journal_path=path)
    assert [event.payload["n"] for event in restored.history()] == [2, 3]
    assert restored.history(event_name="task.started")[0].payload["meta"]["tags"] == ("retained",)
    assert [event.name for event in restored.history(event_name="task.started")] == ["task.started"]
    assert restored.history()[-1].correlation_id == "c3"
    restored.close()


def test_sqlite_journal_persists_before_dispatch_and_fails_closed(tmp_path):
    path = tmp_path / "events.sqlite3"
    bus = EventBus(journal_path=path)
    received = []
    bus.subscribe(lambda event: received.append(event.event_id))
    def fail(_event):
        raise RuntimeError("disk unavailable")
    bus._persist_event = fail
    with pytest.raises(RuntimeError, match="dystrybucja została wstrzymana"):
        bus.publish("task.started", {})
    assert received == []
    assert bus.history() == ()
    bus.close()


def test_sqlite_journal_rejects_directory_and_symlink_paths(tmp_path):
    directory = tmp_path / "not-a-database"
    directory.mkdir()
    with pytest.raises(RuntimeError, match="dziennika"):
        EventBus(journal_path=directory)
    if hasattr(os, "symlink"):
        target = tmp_path / "target.sqlite3"
        target.touch()
        link = tmp_path / "link.sqlite3"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            return
        with pytest.raises(ValueError, match="dowiązania"):
            EventBus(journal_path=link)


def test_sqlite_journal_uses_owner_only_permissions_on_posix(tmp_path):
    if os.name != "posix":
        pytest.skip("Uprawnienia POSIX nie dotyczą tej platformy.")
    path = tmp_path / "private-events.sqlite3"
    bus = EventBus(journal_path=path)
    bus.publish("system.ready", {})
    bus.close()
    assert path.stat().st_mode & 0o777 == 0o600


def test_sqlite_journal_requires_enabled_history(tmp_path):
    with pytest.raises(ValueError, match="historii"):
        EventBus(history_limit=0, journal_path=tmp_path / "events.sqlite3")


def test_sqlite_journal_close_is_idempotent_and_blocks_future_persistence(tmp_path):
    bus = EventBus(journal_path=tmp_path / "events.sqlite3")
    bus.close()
    bus.close()
    with pytest.raises(RuntimeError, match="zamknięty"):
        bus.publish("task.started", {})


def test_agent_engine_emits_safe_task_lifecycle_events(tmp_path):
    from types import SimpleNamespace
    from core.engine import AgentEngine, TaskResult
    from core.event_bus import EventBus

    class Store:
        def recover_interrupted_tasks(self):
            return 0

        def create_task(self, title):
            assert title == "private customer task text"
            return SimpleNamespace(id="task-safe-id")

        def transition(self, task_id, status, **kwargs):
            return SimpleNamespace(id=task_id)

    class Audit:
        def append(self, action, details=None):
            return None

    bus = EventBus(history_limit=8)
    engine = AgentEngine(task_store=Store(), audit=Audit(), event_bus=bus)
    engine._execute = lambda task: TaskResult(task, "plan", "answer", True, "verified")
    result = engine.run("private customer task text")
    assert result.success is True
    events = bus.history(limit=8)
    assert [event.name for event in events] == ["task.started", "task.completed"]
    assert all("private customer" not in repr(event.payload) for event in events)
    assert events[0].payload == {"task_id": "task-safe-id"}
    assert events[1].payload == {"task_id": "task-safe-id", "success": True, "attempts": 0}


def test_agent_engine_failure_event_contains_only_safe_error_code():
    from types import SimpleNamespace
    from core.engine import AgentEngine
    from core.event_bus import EventBus

    class Store:
        def recover_interrupted_tasks(self):
            return 0

        def create_task(self, title):
            return SimpleNamespace(id="task-failure-id")

        def transition(self, task_id, status, **kwargs):
            return SimpleNamespace(id=task_id)

    class Audit:
        def append(self, action, details=None):
            return None

    bus = EventBus(history_limit=8)
    engine = AgentEngine(task_store=Store(), audit=Audit(), event_bus=bus)
    engine._execute = lambda task: (_ for _ in ()).throw(RuntimeError("secret token /private/customer"))
    with pytest.raises(RuntimeError):
        engine.run("private customer task")
    event = next(item for item in bus.history(limit=8) if item.name == "task.failed")
    assert event.payload == {"task_id": "task-failure-id", "error_code": "internal_error"}
    assert "secret token" not in repr(event.payload)
    assert "/private/customer" not in repr(event.payload)


def test_agent_engine_continues_when_event_publication_fails(caplog):
    from types import SimpleNamespace
    from core.engine import AgentEngine, TaskResult
    from core.event_bus import EventBus

    class Store:
        def recover_interrupted_tasks(self):
            return 0

        def create_task(self, title):
            return SimpleNamespace(id="task-observability-failure")

        def transition(self, task_id, status, **kwargs):
            return SimpleNamespace(id=task_id)

    class Audit:
        def append(self, action, details=None):
            return None

    bus = EventBus()
    def fail_publish(name, payload):
        raise OSError("private journal path and secret")
    bus.publish = fail_publish
    engine = AgentEngine(task_store=Store(), audit=Audit(), event_bus=bus)
    engine._execute = lambda task: TaskResult(task, "plan", "answer", True, "verified")
    assert engine.run("ordinary task").success is True
    assert "private journal path" not in caplog.text
    assert "secret" not in caplog.text


def test_sqlite_event_journal_serializes_cross_thread_publish_and_restart(tmp_path):
    import sqlite3
    import threading
    import time
    from core.event_bus import EventBus

    path = tmp_path / "threaded-events.db"
    bus = EventBus(journal_path=path, history_limit=64)
    failures = []

    def publish_range(offset):
        try:
            for index in range(10):
                bus.publish("event.threaded", {"sequence": offset + index})
        except Exception as exc:
            failures.append(type(exc).__name__)

    threads = [threading.Thread(target=publish_range, args=(offset,)) for offset in range(0, 40, 10)]
    for thread in threads:
        thread.start()
    # Windows CI runners can be heavily contended by the parallel Python/installer
    # matrix. Use one shared deadline so the test still has a finite wall-time bound.
    deadline = time.monotonic() + 10
    for thread in threads:
        thread.join(timeout=max(0.0, deadline - time.monotonic()))
    alive = [thread.name for thread in threads if thread.is_alive()]
    assert alive == [], f"EventBus publish workers did not finish before deadline: {alive}"
    assert failures == []
    assert len(bus.history(limit=64)) == 40
    bus.close()
    with closing(sqlite3.connect(path)) as db, db:
        assert db.execute("SELECT COUNT(*) FROM event_journal").fetchone()[0] == 40
    restored = EventBus(journal_path=path, history_limit=64)
    assert len(restored.history(limit=64)) == 40
    restored.close()


def test_agent_engine_connects_tool_audit_by_default(tmp_path):
    from agents.base import BaseAgent
    from core.engine import AgentEngine
    from security.audit import AuditLog
    from storage.task_store import TaskStore
    from tools.tool_executor import ToolExecutor

    audit = AuditLog(tmp_path / "astra.db")
    executor = ToolExecutor()
    engine = AgentEngine(
        agent=BaseAgent(tools=executor),
        task_store=TaskStore(tmp_path / "astra.db"),
        audit=audit,
    )

    assert executor.audit_log is audit
    assert engine.audit is audit


def test_agent_engine_can_defer_tool_audit_until_desktop_security_gate(tmp_path):
    from agents.base import BaseAgent
    from core.engine import AgentEngine
    from security.audit import AuditLog
    from storage.task_store import TaskStore
    from tools.tool_executor import ToolExecutor

    audit = AuditLog(tmp_path / "astra.db")
    executor = ToolExecutor()
    AgentEngine(
        agent=BaseAgent(tools=executor),
        task_store=TaskStore(tmp_path / "astra.db"),
        audit=audit,
        audit_tool_access=False,
    )

    assert executor.audit_log is None


def test_agent_engine_rejects_non_boolean_audit_wiring_option(tmp_path):
    from core.engine import AgentEngine

    with pytest.raises(ValueError, match="audit_tool_access"):
        AgentEngine(audit_tool_access=1)


def test_agent_engine_supports_custom_agent_without_tool_executor():
    from core.engine import AgentEngine

    class MinimalAgent:
        def run(self, task):
            return "ok"

    engine = AgentEngine(agent=MinimalAgent())
    assert engine.agent.run("task") == "ok"



def test_agent_engine_execution_gate_blocks_before_creating_a_task(tmp_path):
    from core.engine import AgentEngine
    from security.execution_gate import ExecutionGate, ExecutionGateError
    from storage.task_store import TaskStore

    store = TaskStore(tmp_path / "gated.db")
    gate = ExecutionGate(tmp_path / "gated.db")
    gate.set_enabled(False)
    engine = AgentEngine(task_store=store, execution_gate=gate)
    with pytest.raises(ExecutionGateError) as error:
        engine.run("should not be admitted")
    assert error.value.code == "execution_paused"
    assert store.list_tasks(limit=10) == []


def test_sqlite_event_journal_rejects_excessive_json_nesting_and_closes(tmp_path):
    import sqlite3

    path = tmp_path / "deep-events.sqlite3"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            """CREATE TABLE event_journal (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                occurred_at TEXT NOT NULL,
                correlation_id TEXT,
                payload_json TEXT NOT NULL
            )"""
        )
        deeply_nested = "[" * 1500 + "0" + "]" * 1500
        db.execute(
            "INSERT INTO event_journal(event_id,name,occurred_at,correlation_id,payload_json) VALUES(?,?,?,?,?)",
            ("deep-event", "event.deep", "2027-01-02T00:00:00+00:00", None, deeply_nested),
        )

    with pytest.raises(RuntimeError, match="dziennika zdarzeń"):
        EventBus(journal_path=path)


def test_sqlite_event_journal_closes_connection_when_setup_fails(monkeypatch, tmp_path):
    import sqlite3

    class FailingConnection:
        closed = False

        def execute(self, statement, *_args):
            if statement == "PRAGMA busy_timeout = 1000":
                raise sqlite3.OperationalError("database is locked")
            return self

        def close(self):
            self.closed = True

    connection = FailingConnection()
    monkeypatch.setattr(sqlite3, "connect", lambda *_args, **_kwargs: connection)

    with pytest.raises(RuntimeError, match="Nie można bezpiecznie otworzyć"):
        EventBus(journal_path=tmp_path / "events.sqlite3")
    assert connection.closed is True


def test_sqlite_event_journal_rejects_oversized_persisted_payload_before_loading(tmp_path):
    import sqlite3

    path = tmp_path / "oversized-events.sqlite3"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            """CREATE TABLE event_journal (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                occurred_at TEXT NOT NULL,
                correlation_id TEXT,
                payload_json TEXT NOT NULL
            )"""
        )
        db.execute(
            "INSERT INTO event_journal(event_id,name,occurred_at,correlation_id,payload_json) VALUES(?,?,?,?,?)",
            ("oversized-event", "event.oversized", "2027-01-02T00:00:00+00:00", None,
             '{"value":"' + ("x" * 4096) + '"}'),
        )

    with pytest.raises(RuntimeError, match="dziennika zdarzeń"):
        EventBus(journal_path=path, max_payload_bytes=128)


def test_sqlite_event_journal_ignores_oversized_rows_outside_retained_history(tmp_path):
    import sqlite3

    path = tmp_path / "bounded-events.sqlite3"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            """CREATE TABLE event_journal (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                occurred_at TEXT NOT NULL,
                correlation_id TEXT,
                payload_json TEXT NOT NULL
            )"""
        )
        db.executemany(
            "INSERT INTO event_journal(event_id,name,occurred_at,correlation_id,payload_json) VALUES(?,?,?,?,?)",
            [
                ("old-oversized", "event.old", "2027-01-02T00:00:00+00:00", None,
                 '{"value":"' + ("x" * 4096) + '"}'),
                ("new-valid", "event.new", "2027-01-02T00:00:01+00:00", None, '{"value":"retained"}'),
            ],
        )

    bus = EventBus(journal_path=path, history_limit=1, max_payload_bytes=128)
    assert len(bus.history()) == 1
    assert bus.history()[0].payload["value"] == "retained"
    bus.close()
