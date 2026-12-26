from __future__ import annotations

import pytest

from security.path_guard import resolve_confined_path


def test_resolve_confined_path_accepts_nested_and_missing_leaf(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "nested").mkdir()
    result = resolve_confined_path(root, "nested/new.txt")
    assert result == root / "nested" / "new.txt"


@pytest.mark.parametrize("value", [
    "", "  ", "../escape", "nested/../../escape", "/etc/passwd",
    "C:\\Windows\\win.ini", "\\\\server\\share", "bad\x00path",
])
def test_resolve_confined_path_rejects_invalid_or_escaping_paths(tmp_path, value):
    root = tmp_path / "workspace"
    root.mkdir()
    with pytest.raises((ValueError, PermissionError)):
        resolve_confined_path(root, value)


def test_resolve_confined_path_rejects_symlink_components(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("private", encoding="utf-8")
    link = root / "linked"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks are unavailable for this account/platform.")
    with pytest.raises(PermissionError, match="dowiązania"):
        resolve_confined_path(root, "linked/secret.txt")


def test_resolve_confined_path_rejects_symlink_leaf(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    target = tmp_path / "secret.txt"
    target.write_text("private", encoding="utf-8")
    link = root / "secret.txt"
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks are unavailable for this account/platform.")
    with pytest.raises(PermissionError, match="dowiązania"):
        resolve_confined_path(root, "secret.txt")


@pytest.mark.skipif(__import__("os").name != "nt", reason="Windows junction path-guard test.")
def test_resolve_confined_path_rejects_junction_components(tmp_path):
    import subprocess

    root = tmp_path / "workspace"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("private", encoding="utf-8")
    junction = root / "linked"
    result = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(junction), str(outside)],
        capture_output=True, text=True, timeout=10,
    )
    if result.returncode != 0:
        pytest.skip("Windows junction creation is unavailable.")
    with pytest.raises(PermissionError, match="junction"):
        resolve_confined_path(root, "linked/secret.txt")
