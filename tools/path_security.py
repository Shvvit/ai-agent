from __future__ import annotations

from pathlib import Path

from security.path_guard import resolve_confined_path


def resolve_workspace_path(workspace: str | Path, relative_path: str) -> Path:
    """Resolve a user path inside a workspace across Windows and POSIX syntax."""
    return resolve_confined_path(workspace, relative_path)
