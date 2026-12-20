from __future__ import annotations

import pytest

from apps.desktop.runtime import DesktopRuntimeController
from tools.file_manager import FileManager
from tools.tool_executor import ToolExecutor


class AuditRecorder:
    def __init__(self, *, fail=False):
        self.events = []
        self.fail = fail

    def append(self, action, *, details=None):
        if self.fail:
            raise OSError("private audit storage detail")
        self.events.append((action, details))


def test_workspace_write_is_audited_without_path_or_content(tmp_path):
    audit = AuditRecorder()
    files = FileManager(tmp_path / "workspace")
    executor = ToolExecutor(file_manager=files, audit_log=audit)

    result = executor.execute("write_file", {"path": "site/index.html", "content": "<h1>private</h1>"})

    assert "site/index.html" in result
    assert audit.events == [(
        "tool.execution.intent",
        {"tool": "write_file", "risk": "workspace_write"},
    )]
    assert "site/index.html" not in repr(audit.events)
    assert "private" not in repr(audit.events)


def test_workspace_write_fails_closed_when_audit_store_is_unavailable(tmp_path):
    audit = AuditRecorder(fail=True)
    files = FileManager(tmp_path / "workspace")
    executor = ToolExecutor(file_manager=files, audit_log=audit)

    with pytest.raises(OSError):
        executor.execute("write_file", {"path": "must-not-exist.txt", "content": "blocked"})

    assert not (files.workspace / "must-not-exist.txt").exists()


def test_read_only_tool_does_not_create_workspace_write_audit_event(tmp_path):
    audit = AuditRecorder()
    files = FileManager(tmp_path / "workspace")
    files.write_file("readme.txt", "safe")
    executor = ToolExecutor(file_manager=files, audit_log=audit)

    assert executor.execute("read_file", {"path": "readme.txt"}) == "safe"
    assert audit.events == [(
        "tool.execution.intent",
        {"tool": "read_file", "risk": "read_only"},
    )]


class FakeWorker:
    def __init__(self, engine):
        self.engine = engine
        self.event_bus = None


class FakeAudit(AuditRecorder):
    def verify(self):
        return True, 3, None


def test_desktop_security_module_attaches_and_detaches_audit_from_owned_agents(tmp_path):
    from types import SimpleNamespace

    executor = ToolExecutor(file_manager=FileManager(tmp_path / "workspace"))
    engine = SimpleNamespace(agent=SimpleNamespace(tools=executor), event_bus=None)
    audit = FakeAudit()
    controller = DesktopRuntimeController(
        FakeWorker(engine), audit, tmp_path / "data", engines=(engine,),
    )

    controller._start_security()
    assert executor.audit_log is audit
    assert audit.events[0][0] == "desktop.runtime.security.started"

    controller._stop_security()
    assert executor.audit_log is None
    assert audit.events[-1][0] == "desktop.runtime.security.stopped"


def test_desktop_security_does_not_attach_audit_when_integrity_check_fails(tmp_path):
    from types import SimpleNamespace

    class InvalidAudit(FakeAudit):
        def verify(self):
            return False, 3, "tampered"

    executor = ToolExecutor(file_manager=FileManager(tmp_path / "workspace"))
    engine = SimpleNamespace(agent=SimpleNamespace(tools=executor), event_bus=None)
    controller = DesktopRuntimeController(
        FakeWorker(engine), InvalidAudit(), tmp_path / "data", engines=(engine,),
    )

    with pytest.raises(RuntimeError, match="integrity"):
        controller._start_security()
    assert executor.audit_log is None


def test_desktop_security_keeps_audit_attached_if_shutdown_audit_write_fails(tmp_path):
    from types import SimpleNamespace

    class FailingStopAudit(FakeAudit):
        def append(self, action, *, details=None):
            if action == "desktop.runtime.security.stopped":
                raise OSError("audit unavailable")
            super().append(action, details=details)

    executor = ToolExecutor(file_manager=FileManager(tmp_path / "workspace"))
    engine = SimpleNamespace(agent=SimpleNamespace(tools=executor), event_bus=None)
    audit = FailingStopAudit()
    controller = DesktopRuntimeController(
        FakeWorker(engine), audit, tmp_path / "data", engines=(engine,),
    )
    controller._start_security()

    with pytest.raises(OSError):
        controller._stop_security()

    assert executor.audit_log is audit


def test_all_registered_tool_intents_are_audited_without_arguments(tmp_path):
    audit = AuditRecorder()
    files = FileManager(tmp_path / "workspace")
    files.write_file("app.py", "print('safe')")
    executor = ToolExecutor(file_manager=files, audit_log=audit)

    executor.execute("validate_python_syntax", {"path": "app.py"})

    assert audit.events == [(
        "tool.execution.intent",
        {"tool": "validate_python_syntax", "risk": "validation"},
    )]
    assert "app.py" not in repr(audit.events)
    assert "safe" not in repr(audit.events)


def test_audit_failure_blocks_read_and_validation_operations(tmp_path):
    audit = AuditRecorder(fail=True)
    files = FileManager(tmp_path / "workspace")
    files.write_file("readme.txt", "secret-ish content")
    executor = ToolExecutor(file_manager=files, audit_log=audit)

    with pytest.raises(OSError):
        executor.execute("read_file", {"path": "readme.txt"})
    with pytest.raises(OSError):
        executor.execute("validate_python_syntax", {"path": "readme.txt"})


def test_denied_tool_attempts_are_audited_without_arguments(tmp_path):
    audit = AuditRecorder()
    executor = ToolExecutor(file_manager=FileManager(tmp_path / "workspace"), audit_log=audit)

    with pytest.raises(PermissionError):
        executor.execute("run_python", {"path": "secret.py", "token": "never-log"})
    with pytest.raises(ValueError):
        executor.execute("read_file", {"path": "readme.txt", "extra": "never-log"})

    assert audit.events == [
        ("tool.execution.denied", {"tool": "run_python", "risk": "unknown", "reason": "not_model_callable"}),
        ("tool.execution.denied", {"tool": "read_file", "risk": "unknown", "reason": "ValueError"}),
    ]
    assert "secret.py" not in repr(audit.events)
    assert "never-log" not in repr(audit.events)


def test_malformed_tool_name_is_redacted_in_denial_audit(tmp_path):
    audit = AuditRecorder()
    executor = ToolExecutor(file_manager=FileManager(tmp_path / "workspace"), audit_log=audit)

    with pytest.raises((ValueError, TypeError)):
        executor.execute("bad\nname", {})

    assert audit.events == [(
        "tool.execution.denied",
        {"tool": "unknown", "risk": "unknown", "reason": "ValueError"},
    )]


def test_pre_dispatch_invalid_json_is_audited_without_payload(tmp_path):
    audit = AuditRecorder()
    executor = ToolExecutor(file_manager=FileManager(tmp_path / "workspace"), audit_log=audit)

    executor.record_denial("read_file", reason="InvalidJSON")

    assert audit.events == [(
        "tool.execution.denied",
        {"tool": "read_file", "risk": "unknown", "reason": "InvalidJSON"},
    )]


def test_validation_tools_have_validation_risk_classification():
    from tools.registry import DEFAULT_TOOL_REGISTRY

    assert DEFAULT_TOOL_REGISTRY.get("validate_python_syntax").risk == "validation"
    assert DEFAULT_TOOL_REGISTRY.get("validate_static_html").risk == "validation"
