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



@pytest.mark.parametrize(
    "path",
    [".env", ".env.production", "credentials.json", "secrets.json", "id_rsa", "private.pem", "data.db", ".ssh/id_ed25519", ".git/config"],
)
def test_file_manager_blocks_secret_and_database_paths(tmp_path, path):
    files = FileManager(tmp_path / "workspace")
    with pytest.raises(PermissionError):
        files.read_file(path)
    with pytest.raises(PermissionError):
        files.write_file(path, "secret")


def test_file_manager_allows_env_example_template(tmp_path):
    files = FileManager(tmp_path / "workspace")
    files.write_file(".env.example", "AI_ENABLED=false")
    assert files.read_file(".env.example") == "AI_ENABLED=false"


def test_file_listing_is_bounded_and_hides_secrets(tmp_path):
    files = FileManager(tmp_path / "workspace")
    files.write_file("app.py", "print('ok')")
    (files.workspace / ".env").write_text("API_KEY=secret", encoding="utf-8")
    (files.workspace / "nested").mkdir()
    result = files.list_files(".", limit=10)
    names = {item["name"] for item in result["entries"]}
    assert "app.py" in names and "nested" in names
    assert ".env" not in names
    assert result["truncated"] is False


def test_tool_executor_exposes_safe_inspection_tools(tmp_path):
    import json

    files = FileManager(tmp_path / "workspace")
    runner = TestRunner(workspace=files.workspace)
    executor = ToolExecutor(file_manager=files, test_runner=runner)
    files.write_file("check.py", "value = 1" + chr(10))
    syntax = json.loads(executor.execute("validate_python_syntax", {"path": "check.py"}))
    assert syntax["passed"] is True
    files.write_file(
        "index.html",
        "<!doctype html><html lang='pl'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Test</title></head><body><main><h1>Test</h1><a href='#contact'>Contact</a><section id='contact'>Contact</section></main></body></html>",
    )
    html_result = json.loads(executor.execute("validate_static_html", {"path": "index.html"}))
    assert html_result["passed"] is True
    listing = json.loads(executor.execute("list_files", {"path": ".", "limit": 10}))
    assert any(item["name"] == "index.html" for item in listing["entries"])


@pytest.mark.skipif(__import__("os").name != "posix", reason="Descriptor-relative operations are POSIX-only.")
def test_file_manager_rejects_symlinked_parent_for_read_and_write(tmp_path):
    files = FileManager(tmp_path / "workspace")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("private", encoding="utf-8")
    (files.workspace / "linked").symlink_to(outside, target_is_directory=True)
    with pytest.raises(PermissionError):
        files.read_file("linked/secret.txt")
    with pytest.raises(PermissionError):
        files.write_file("linked/new.txt", "blocked")
    assert not (outside / "new.txt").exists()


@pytest.mark.skipif(__import__("os").name != "posix", reason="Descriptor-relative operations are POSIX-only.")
def test_file_manager_rejects_symlink_leaf_for_read_and_write(tmp_path):
    files = FileManager(tmp_path / "workspace")
    outside = tmp_path / "outside.txt"
    outside.write_text("private", encoding="utf-8")
    (files.workspace / "linked.txt").symlink_to(outside)
    from tools.windows_file_manager import WindowsWorkspaceAccess
    access = WindowsWorkspaceAccess(files.workspace, files.max_file_bytes)
    with pytest.raises(PermissionError):
        access.read_bytes(("linked.txt",))
    with pytest.raises(PermissionError):
        access.write_bytes(("linked.txt",), b"blocked")
    from tools.windows_file_manager import WindowsWorkspaceAccess
    access = WindowsWorkspaceAccess(files.workspace, files.max_file_bytes)
    with pytest.raises(PermissionError):
        access.read_bytes(("linked.txt",))
    with pytest.raises(PermissionError):
        access.write_bytes(("linked.txt",), b"blocked")
    with pytest.raises(PermissionError):
        files.read_file("linked.txt")
    with pytest.raises(PermissionError):
        files.write_file("linked.txt", "blocked")
    assert outside.read_text(encoding="utf-8") == "private"


@pytest.mark.skipif(__import__("os").name != "posix", reason="Descriptor-relative operations are POSIX-only.")
def test_file_manager_creates_private_files_and_directories(tmp_path):
    files = FileManager(tmp_path / "workspace")
    files.write_file("private/nested.txt", "safe")
    assert (files.workspace / "private").stat().st_mode & 0o777 == 0o700
    assert (files.workspace / "private/nested.txt").stat().st_mode & 0o777 == 0o600


def test_file_manager_rejects_boolean_size_limit(tmp_path):
    with pytest.raises(ValueError):
        FileManager(tmp_path / "workspace", max_file_bytes=True)


@pytest.mark.skipif(__import__("os").name != "posix" or not hasattr(__import__("os"), "mkfifo"), reason="POSIX FIFO required.")
def test_file_manager_rejects_fifo_without_blocking(tmp_path):
    import os

    files = FileManager(tmp_path / "workspace")
    fifo = files.workspace / "pipe"
    os.mkfifo(fifo)
    with pytest.raises(PermissionError, match="zwykłych plików"):
        files.read_file("pipe")
    with pytest.raises(PermissionError, match="zwykłych plików"):
        files.write_file("pipe", "blocked")
    assert fifo.is_fifo()


def test_file_manager_path_fallback_supports_bounded_nested_io(tmp_path):
    files = FileManager(tmp_path / "workspace")
    # Exercise the portable fallback on POSIX and the native handle path on Windows.
    files._descriptor_io = False

    files.write_file("nested/folder/example.txt", "fallback works")
    assert files.read_file("nested/folder/example.txt") == "fallback works"
    listing = files.list_files("nested/folder")
    assert [entry["name"] for entry in listing["entries"]] == ["example.txt"]


def test_file_manager_path_fallback_rejects_symlink_components(tmp_path):
    files = FileManager(tmp_path / "workspace")
    # This verifies static symlink rejection only; it does not prove TOCTOU
    # resistance against a concurrent process replacing a path component.
    files._descriptor_io = False

    outside = tmp_path / "outside"
    outside.mkdir()
    secret = outside / "secret.txt"
    secret.write_text("private", encoding="utf-8")
    linked_directory = files.workspace / "linked-directory"
    linked_file = files.workspace / "linked-file.txt"
    try:
        linked_directory.symlink_to(outside, target_is_directory=True)
        linked_file.symlink_to(secret)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available for this account/platform.")

    with pytest.raises(PermissionError):
        files.read_file("linked-directory/secret.txt")
    with pytest.raises(PermissionError):
        files.write_file("linked-directory/new.txt", "blocked")
    with pytest.raises(PermissionError):
        files.list_files("linked-directory")
    with pytest.raises(PermissionError):
        files.read_file("linked-file.txt")
    with pytest.raises(PermissionError):
        files.write_file("linked-file.txt", "blocked")

    assert secret.read_text(encoding="utf-8") == "private"
    assert not (outside / "new.txt").exists()


@pytest.mark.skipif(__import__("os").name != "nt", reason="Native handle race checks require Windows.")
def test_windows_file_manager_pins_parent_directory_against_rename(tmp_path):
    import os
    from tools.windows_file_manager import WindowsWorkspaceAccess

    files = FileManager(tmp_path / "workspace")
    (files.workspace / "nested").mkdir()
    access = WindowsWorkspaceAccess(files.workspace, files.max_file_bytes)
    handles, _, _ = access._open_chain(("nested",), create=False)
    try:
        with pytest.raises(OSError):
            os.rename(files.workspace / "nested", files.workspace / "renamed")
        assert (files.workspace / "nested").is_dir()
    finally:
        access._close_all(handles)


@pytest.mark.skipif(__import__("os").name != "nt", reason="Native Windows reparse-point behavior.")
def test_windows_file_manager_rejects_reparse_parent_for_all_io(tmp_path):
    import os

    files = FileManager(tmp_path / "workspace")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("private", encoding="utf-8")
    link = files.workspace / "linked"
    try:
        os.symlink(outside, link, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available for this Windows account.")
    from tools.windows_file_manager import WindowsWorkspaceAccess
    access = WindowsWorkspaceAccess(files.workspace, files.max_file_bytes)
    with pytest.raises(PermissionError):
        access.read_bytes(("linked", "secret.txt"))
    with pytest.raises(PermissionError):
        access.write_bytes(("linked", "new.txt"), b"blocked")
    with pytest.raises(PermissionError):
        access.list_files(("linked",), limit=10, scan_limit=1000)
    with pytest.raises(PermissionError):
        access.read_bytes(("..", "outside.txt"))
    with pytest.raises(PermissionError):
        access.write_bytes(("..", "outside.txt"), b"blocked")
    with pytest.raises(PermissionError):
        access.list_files(("..",), limit=10, scan_limit=1000)
    with pytest.raises(PermissionError):
        access.read_bytes(("bad\x00name.txt",))
    with pytest.raises(PermissionError):
        access.read_bytes(("NUL.txt",))
    with pytest.raises(PermissionError):
        files.read_file("linked/secret.txt")
    with pytest.raises(PermissionError):
        files.write_file("linked/new.txt", "blocked")
    with pytest.raises(PermissionError):
        files.list_files("linked")
    assert not (outside / "new.txt").exists()


@pytest.mark.skipif(__import__("os").name != "nt", reason="Native Windows reparse-point behavior.")
def test_windows_file_manager_rejects_leaf_reparse_and_preserves_target(tmp_path):
    import os
    from tools.windows_file_manager import WindowsWorkspaceAccess

    files = FileManager(tmp_path / "workspace")
    outside = tmp_path / "outside.txt"
    outside.write_text("private", encoding="utf-8")
    link = files.workspace / "linked.txt"
    try:
        os.symlink(outside, link)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available for this Windows account.")
    access = WindowsWorkspaceAccess(files.workspace, files.max_file_bytes)
    with pytest.raises(PermissionError):
        access.read_bytes(("linked.txt",))
    with pytest.raises(PermissionError):
        access.write_bytes(("linked.txt",), b"blocked")
    with pytest.raises(PermissionError):
        files.read_file("linked.txt")
    with pytest.raises(PermissionError):
        files.write_file("linked.txt", "blocked")
    assert outside.read_text(encoding="utf-8") == "private"


@pytest.mark.skipif(__import__("os").name != "nt", reason="Native Windows hard-link behavior.")
def test_windows_file_manager_rejects_hardlinked_leaf(tmp_path):
    import os
    from tools.windows_file_manager import WindowsWorkspaceAccess

    files = FileManager(tmp_path / "workspace")
    outside = tmp_path / "outside.txt"
    outside.write_text("private", encoding="utf-8")
    linked = files.workspace / "linked.txt"
    try:
        os.link(outside, linked)
    except OSError:
        pytest.skip("Hard-link creation is not available for this Windows account.")
    access = WindowsWorkspaceAccess(files.workspace, files.max_file_bytes)
    with pytest.raises(PermissionError):
        access.read_bytes(("linked.txt",))
    with pytest.raises(PermissionError):
        access.write_bytes(("linked.txt",), b"blocked")
    with pytest.raises(PermissionError):
        files.read_file("linked.txt")
    with pytest.raises(PermissionError):
        files.write_file("linked.txt", "blocked")
    assert outside.read_text(encoding="utf-8") == "private"
