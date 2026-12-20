from __future__ import annotations

import pytest

from sandbox.environment import SandboxEnvironment
from sandbox.output_capture import capture_output
from sandbox.resource_limits import ResourceLimits
from sandbox.timeout import ExecutionDeadline
from security.command_guard import CommandGuard
from security.permissions import PermissionManager


def test_command_guard_validates_argv_without_shell():
    guard = CommandGuard(("git",))
    result = guard.validate(["git", "status", "--short"])
    assert result.executable == "git"
    assert result.arguments == ("status", "--short")
    with pytest.raises(PermissionError):
        guard.validate(["sh", "-c", "echo unsafe"])
    with pytest.raises(PermissionError):
        guard.validate(["git", "status; whoami"])
    with pytest.raises(PermissionError):
        guard.validate(["/usr/bin/python", "script.py"])
    with pytest.raises(PermissionError):
        guard.validate(["/tmp/attacker/git", "status"])


def test_command_guard_bounds_input():
    with pytest.raises(ValueError):
        CommandGuard(("git",), max_args=0)
    with pytest.raises(ValueError):
        CommandGuard(("git",)).validate(["git", "x" * 4097])


def test_sandbox_environment_does_not_inherit_secrets(tmp_path, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-value")
    env = SandboxEnvironment(workspace).build({"ASTRA_JOB_MODE": "test"})
    assert "OPENROUTER_API_KEY" not in env
    assert env["ASTRA_JOB_MODE"] == "test"
    assert "PATH" in env


def test_sandbox_environment_rejects_unapproved_variables(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    with pytest.raises(PermissionError):
        SandboxEnvironment(workspace).build({"API_KEY": "secret"})
    with pytest.raises(ValueError):
        SandboxEnvironment(workspace).build({"ASTRA_JOB_BAD": "x\x00y"})


def test_output_capture_is_bounded_and_reports_truncation():
    result = capture_output(b"0123456789", max_bytes=4)
    assert result.text.endswith("6789")
    assert result.truncated
    assert result.original_bytes == 10
    assert "6 bajtów" in result.text


def test_output_capture_rejects_invalid_limits():
    with pytest.raises(ValueError):
        capture_output(b"x", max_bytes=0)


def test_deadline_uses_monotonic_remaining_time():
    now = [10.0]
    deadline = ExecutionDeadline(2, clock=lambda: now[0])
    assert deadline.remaining() == 2
    now[0] = 12.1
    assert deadline.expired
    with pytest.raises(TimeoutError):
        deadline.require_time()


def test_deadline_rejects_non_finite_values():
    with pytest.raises(ValueError):
        ExecutionDeadline(float("inf"))


def test_permission_manager_requires_action_bound_one_use_approval():
    manager = PermissionManager()
    approval = manager.request_approval("delete:workspace/file.txt")
    assert not manager.authorize("delete:workspace/other.txt", approval.token).allowed
    # Mismatched action consumes the token; the same approval cannot be replayed.
    assert not manager.authorize("delete:workspace/file.txt", approval.token).allowed
    second = manager.request_approval("delete:workspace/file.txt")
    assert manager.authorize("delete:workspace/file.txt", second.token).allowed


def test_sandbox_permissions_reject_unknown_and_host_capabilities():
    from sandbox.permissions import SandboxPermissions

    permissions = SandboxPermissions()
    with pytest.raises(PermissionError):
        permissions.require("network")
    with pytest.raises(ValueError):
        permissions.require("unknown")
    with pytest.raises(PermissionError):
        SandboxPermissions(host_process_control=True).require("host_process_control")



def test_sandbox_environment_rejects_custom_or_unbounded_path(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    for path in ("relative/bin", "/tmp/untrusted", "x" * 1025, "/bin\x00:/usr/bin"):
        with pytest.raises((ValueError, PermissionError)):
            SandboxEnvironment(workspace, path_value=path)


def test_sandbox_environment_bounds_extra_variable_names_and_utf8_bytes(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    env = SandboxEnvironment(workspace)
    with pytest.raises(PermissionError):
        env.build({"ASTRA_JOB_mode": "lowercase"})
    with pytest.raises(PermissionError):
        env.build({"ASTRA_JOB_" + "A" * 55: "x"})
    with pytest.raises(ValueError):
        env.build({"ASTRA_JOB_VALUE": "x" * 4097})
    with pytest.raises(ValueError):
        env.build({"ASTRA_JOB_VALUE": "\ud800"})


def test_sandbox_permissions_rejects_non_text_capability():
    from sandbox.permissions import SandboxPermissions

    with pytest.raises(ValueError):
        SandboxPermissions().require([])
