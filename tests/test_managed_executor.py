from __future__ import annotations

import io
from types import SimpleNamespace
import os
import subprocess
import sys
import time

import pytest

from sandbox.resource_limits import ResourceLimits
from tools.managed_executor import (
    ManagedExecutor,
    _kill_process_group,
    _read_limited_output,
)


def test_output_reader_keeps_only_bounded_tail_and_marks_truncation():
    stream = io.BytesIO(b"0123456789")
    assert _read_limited_output(stream, 4) == "[... obcięto wcześniejsze 6 bajtów ...]\n6789"


def test_output_reader_preserves_short_output():
    stream = io.BytesIO("Astra działa".encode("utf-8"))
    assert _read_limited_output(stream, 256) == "Astra działa"


@pytest.mark.skipif(os.name != "posix", reason="Process-group termination uses POSIX sessions")
def test_kill_process_group_terminates_parent_and_waits():
    process = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    _kill_process_group(process)
    assert process.poll() is not None


def test_executor_rejects_missing_or_invalid_approval_before_platform_check(tmp_path, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "task.py").write_text("print('no')", encoding="utf-8")
    executor = ManagedExecutor(workspace, approval_check=lambda token, action: False)
    monkeypatch.setattr("tools.managed_executor.sys.platform", "win32")
    with pytest.raises(PermissionError, match="jednorazowej zgody"):
        executor.run_python("task.py", "invalid")


def test_executor_fails_closed_on_non_linux_after_valid_approval(tmp_path, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "task.py").write_text("print('no')", encoding="utf-8")
    executor = ManagedExecutor(
        workspace,
        approval_check=lambda token, action: token == "approved" and action == "python:task.py",
    )
    monkeypatch.setattr("tools.managed_executor.sys.platform", "win32")
    with pytest.raises(RuntimeError, match="wyłącznie na Linux"):
        executor.run_python("task.py", "approved")



def test_executor_applies_configured_resource_limits(tmp_path, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    script = workspace / "task.py"
    script.write_text("print('safe')", encoding="utf-8")
    limits = ResourceLimits(
        cpu_seconds=7, wall_seconds=12, memory_bytes=64 * 1024 * 1024,
        file_bytes=2 * 1024 * 1024, process_count=4, open_files=16,
        output_bytes=4096,
    )
    executor = ManagedExecutor(
        workspace, approval_check=lambda token, action: True,
        timeout_seconds=30, output_limit=16384, resource_limits=limits,
    )
    monkeypatch.setattr("tools.managed_executor.sys.platform", "linux")
    monkeypatch.setattr("tools.managed_executor.shutil.which", lambda name: f"/usr/bin/{name}")
    captured = {}

    class FakeProcess:
        pid = 123456
        def wait(self, timeout):
            captured["timeout"] = timeout
            return 0

    def fake_popen(command, **kwargs):
        captured["command"] = command
        return FakeProcess()

    monkeypatch.setattr("tools.managed_executor.subprocess.Popen", fake_popen)
    result = executor.run_python("task.py", "approved")

    assert result.return_code == 0
    assert captured["timeout"] == 12
    command = captured["command"]
    assert "--as=67108864" in command
    assert "--cpu=7" in command
    assert "--nproc=4" in command
    assert "--nofile=16" in command
    assert "--fsize=2097152" in command


def test_executor_rejects_invalid_resource_configuration(tmp_path):
    with pytest.raises(TypeError):
        ManagedExecutor(tmp_path, resource_limits={})
    with pytest.raises(ValueError):
        ManagedExecutor(tmp_path, timeout_seconds=True)
    with pytest.raises(ValueError):
        ManagedExecutor(tmp_path, output_limit=True)
