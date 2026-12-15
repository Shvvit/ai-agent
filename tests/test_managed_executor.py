from __future__ import annotations

import io
import os
import subprocess
import sys
import time

import pytest

from tools.managed_executor import (
    ManagedExecutor,
    _kill_process_group,
    _read_limited_output,
)


def test_output_reader_keeps_only_bounded_tail_and_marks_truncation():
    stream = io.BytesIO(b"0123456789")
    assert _read_limited_output(stream, 4) == "[... obcięto wcześniejsze 6 bajtów ...]\\n6789"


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
