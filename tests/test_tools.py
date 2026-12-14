from __future__ import annotations

import pytest

from tools.file_manager import FileManager
from tools.test_runner import TestRunner
from tools.tool_executor import ToolExecutor


def test_write_and_read_file(tmp_path):
    files = FileManager(tmp_path / "workspace")
    files.write_file("example.txt", "Własne AI działa")
    assert files.read_file("example.txt") == "Własne AI działa"


def test_write_file_creates_subdirectories(tmp_path):
    files = FileManager(tmp_path / "workspace")
    files.write_file("folder/subfolder/example.txt", "test")
    assert files.read_file("folder/subfolder/example.txt") == "test"


def test_read_missing_file_raises_error(tmp_path):
    files = FileManager(tmp_path / "workspace")
    with pytest.raises(FileNotFoundError):
        files.read_file("missing.txt")


@pytest.mark.parametrize("path", ["../outside.txt", "..\\outside.txt", "folder/../../outside.txt"])
def test_path_traversal_is_blocked(tmp_path, path):
    files = FileManager(tmp_path / "workspace")
    with pytest.raises(PermissionError):
        files.write_file(path, "nie powinno się zapisać")


def test_absolute_path_is_blocked(tmp_path):
    files = FileManager(tmp_path / "workspace")
    with pytest.raises(PermissionError):
        files.read_file(str(tmp_path / "outside.txt"))


def test_tool_executor_rejects_unknown_tool(tmp_path):
    files = FileManager(tmp_path / "workspace")
    runner = TestRunner(workspace=files.workspace)
    executor = ToolExecutor(file_manager=files, test_runner=runner)
    with pytest.raises(ValueError, match="Nieznane narzędzie"):
        executor.execute("unknown_tool", {})


def test_tool_executor_writes_file(tmp_path):
    files = FileManager(tmp_path / "workspace")
    runner = TestRunner(workspace=files.workspace)
    executor = ToolExecutor(file_manager=files, test_runner=runner)
    result = executor.execute("write_file", {"path": "created.txt", "content": "OK"})
    assert "Zapisano plik" in result
    assert files.read_file("created.txt") == "OK"



@pytest.mark.parametrize("path", [r"C:\Windows\system.ini", r"\\server\share\secret.txt"])
def test_windows_absolute_paths_are_blocked(tmp_path, path):
    files = FileManager(tmp_path / "workspace")
    with pytest.raises(PermissionError):
        files.read_file(path)


def test_null_byte_path_is_rejected(tmp_path):
    files = FileManager(tmp_path / "workspace")
    with pytest.raises(ValueError):
        files.read_file("bad\x00name.txt")


def test_test_runner_blocks_windows_style_traversal(tmp_path):
    files = FileManager(tmp_path / "workspace")
    runner = TestRunner(workspace=files.workspace)
    with pytest.raises(PermissionError):
        runner.run_python(r"..\outside.py")



def test_python_validation_never_executes_workspace_code(tmp_path):
    files = FileManager(tmp_path / "workspace")
    runner = TestRunner(workspace=files.workspace)
    marker = tmp_path / "should-not-exist.txt"
    files.write_file(
        "payload.py",
        "from pathlib import Path\n"
        f"Path({str(marker)!r}).write_text('executed')\n"
    )
    result = runner.run_python("payload.py")
    assert result.success
    assert "nie został uruchomiony" in result.output
    assert not marker.exists()


def test_python_validation_reports_syntax_error_without_execution(tmp_path):
    files = FileManager(tmp_path / "workspace")
    runner = TestRunner(workspace=files.workspace)
    files.write_file("broken.py", "def unfinished(:\n    pass\n")
    result = runner.run_python("broken.py")
    assert not result.success
    assert "Błąd składni" in result.output



def test_file_manager_enforces_size_limit_and_preserves_existing_file(tmp_path):
    files = FileManager(tmp_path / "workspace", max_file_bytes=8)
    files.write_file("bounded.txt", "safe")
    with pytest.raises(ValueError, match="przekracza limit"):
        files.write_file("bounded.txt", "this is too large")
    assert files.read_file("bounded.txt") == "safe"


def test_file_manager_rejects_oversized_existing_file(tmp_path):
    files = FileManager(tmp_path / "workspace", max_file_bytes=8)
    (files.workspace / "large.txt").write_bytes(b"x" * 9)
    with pytest.raises(ValueError, match="przekracza limit"):
        files.read_file("large.txt")
