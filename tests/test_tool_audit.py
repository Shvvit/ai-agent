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


def test_workspace_write_requires_explicit_one_operation_approval(tmp_path):
    from security.permissions import ToolPermissionPolicy

    audit = AuditRecorder()
    files = FileManager(tmp_path / "workspace")
    seen = []
    def approve(tool, details):
        seen.append((tool, details))
        return True
    executor = ToolExecutor(
        file_manager=files, audit_log=audit,
        permission_policy=ToolPermissionPolicy(approval_callback=approve),
    )
    executor.execute("write_file", {"path": "approved.txt", "content": "safe"})
    assert files.read_file("approved.txt") == "safe"
    assert seen[0][0] == "write_file"
    assert seen[0][1]["path"] == "approved.txt"
    assert seen[0][1]["content_bytes"] == 4
    assert "safe" not in repr(seen)
    assert len(seen[0][1]["content_sha256"]) == 64
    assert audit.events[-1] == (
        "tool.execution.approved",
        {"tool": "write_file", "risk": "workspace_write", "reason": "approved_once"},
    )


def test_workspace_write_denied_without_approval_callback_or_on_denial(tmp_path):
    from security.permissions import ToolPermissionPolicy

    audit = AuditRecorder()
    files = FileManager(tmp_path / "workspace")
    executor = ToolExecutor(file_manager=files, audit_log=audit, permission_policy=ToolPermissionPolicy())
    with pytest.raises(PermissionError):
        executor.execute("write_file", {"path": "blocked.txt", "content": "blocked"})
    assert not (files.workspace / "blocked.txt").exists()
    assert audit.events[-1] == (
        "tool.execution.denied",
        {"tool": "write_file", "risk": "workspace_write", "reason": "approval_unavailable"},
    )

    denied = ToolExecutor(
        file_manager=files, audit_log=audit,
        permission_policy=ToolPermissionPolicy(approval_callback=lambda *_: False),
    )
    with pytest.raises(PermissionError):
        denied.execute("write_file", {"path": "also-blocked.txt", "content": "blocked"})
    assert not (files.workspace / "also-blocked.txt").exists()


def test_policy_blocks_write_when_security_audit_is_detached(tmp_path):
    from security.permissions import ToolPermissionPolicy

    files = FileManager(tmp_path / "workspace")
    executor = ToolExecutor(
        file_manager=files,
        permission_policy=ToolPermissionPolicy(approval_callback=lambda *_: True),
    )
    with pytest.raises(PermissionError):
        executor.execute("write_file", {"path": "no-audit.txt", "content": "blocked"})
    assert not (files.workspace / "no-audit.txt").exists()


def test_permission_policy_denies_unknown_risk_and_invalid_configuration():
    from security.permissions import ToolPermissionPolicy

    with pytest.raises(ValueError):
        ToolPermissionPolicy(allowed_risks=("unknown",))
    with pytest.raises(ValueError):
        ToolPermissionPolicy(allowed_risks=("read_only",), approval_risks=("workspace_write",))
    policy = ToolPermissionPolicy(allowed_risks=("read_only",), approval_risks=())
    assert not policy.authorize("tool", "workspace_write").allowed


def test_agent_engine_installs_deny_by_default_write_policy_for_cli_and_workers(tmp_path):
    from agents.base import BaseAgent
    from core.engine import AgentEngine
    from security.permissions import ToolPermissionPolicy

    audit = AuditRecorder()
    files = FileManager(tmp_path / "workspace")
    executor = ToolExecutor(file_manager=files)
    AgentEngine(agent=BaseAgent(tools=executor), audit=audit)

    assert isinstance(executor.permission_policy, ToolPermissionPolicy)
    assert executor.audit_log is audit
    with pytest.raises(PermissionError):
        executor.execute("write_file", {"path": "unapproved.txt", "content": "blocked"})
    assert not (files.workspace / "unapproved.txt").exists()
    assert audit.events[-1] == (
        "tool.execution.denied",
        {"tool": "write_file", "risk": "workspace_write", "reason": "approval_unavailable"},
    )


def test_agent_engine_preserves_explicit_desktop_approval_policy(tmp_path):
    from agents.base import BaseAgent
    from core.engine import AgentEngine
    from security.permissions import ToolPermissionPolicy

    callback = lambda *_: True
    policy = ToolPermissionPolicy(approval_callback=callback)
    executor = ToolExecutor(file_manager=FileManager(tmp_path / "workspace"), permission_policy=policy)
    AgentEngine(agent=BaseAgent(tools=executor), audit=AuditRecorder())
    assert executor.permission_policy is policy


def test_approval_audit_failure_blocks_workspace_write(tmp_path):
    from security.permissions import ToolPermissionPolicy

    class FailApprovalAudit(AuditRecorder):
        def append(self, action, *, details=None):
            if action == "tool.execution.approved":
                raise OSError("approval audit unavailable")
            super().append(action, details=details)

    audit = FailApprovalAudit()
    files = FileManager(tmp_path / "workspace")
    executor = ToolExecutor(
        file_manager=files, audit_log=audit,
        permission_policy=ToolPermissionPolicy(approval_callback=lambda *_: True),
    )
    with pytest.raises(OSError):
        executor.execute("write_file", {"path": "audit-fail.txt", "content": "blocked"})
    assert not (files.workspace / "audit-fail.txt").exists()
