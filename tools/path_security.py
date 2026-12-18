from __future__ import annotations

from pathlib import Path, PureWindowsPath


def resolve_workspace_path(workspace: str | Path, relative_path: str) -> Path:
    """Resolve a user path inside a workspace across Windows and POSIX syntax."""
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise ValueError("Ścieżka musi być niepustym tekstem.")
    if "\x00" in relative_path:
        raise ValueError("Ścieżka zawiera niedozwolony znak.")

    root = Path(workspace).expanduser().resolve()
    windows_path = PureWindowsPath(relative_path)
    native_path = Path(relative_path)
    if native_path.is_absolute() or windows_path.is_absolute() or windows_path.drive:
        raise PermissionError("Wymagana jest względna ścieżka wewnątrz workspace.")

    normalized = relative_path.replace("\\", "/")
    candidate = Path(normalized)
    if any(part == ".." for part in candidate.parts):
        raise PermissionError("Segment '..' jest zabroniony.")

    resolved = (root / candidate).resolve()
    if not resolved.is_relative_to(root):
        raise PermissionError("Dostęp poza workspace jest zabroniony.")

    current = root
    for part in candidate.parts:
        if part in ("", "."):
            continue
        current = current / part
        if current.is_symlink():
            raise PermissionError("Dostęp przez dowiązania symboliczne jest zabroniony.")
    return resolved
