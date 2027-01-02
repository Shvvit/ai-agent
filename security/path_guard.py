from __future__ import annotations

import os
from pathlib import Path, PureWindowsPath


def resolve_confined_path(root: str | Path, relative_path: str) -> Path:
    """Resolve a relative path below root and reject traversal and symlink components.

    This validates local workspace paths. Callers must still use safe file-opening
    primitives for operations exposed to concurrent, untrusted writers; resolving
    a pathname alone cannot eliminate TOCTOU races.
    """
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise ValueError("Ścieżka musi być niepustym tekstem.")
    if "\x00" in relative_path:
        raise ValueError("Ścieżka zawiera niedozwolony znak.")

    root_path = Path(root).expanduser().resolve()
    windows_path = PureWindowsPath(relative_path)
    native_path = Path(relative_path)
    if native_path.is_absolute() or windows_path.is_absolute() or windows_path.drive:
        raise PermissionError("Wymagana jest względna ścieżka wewnątrz workspace.")

    normalized = relative_path.replace("\\", "/")
    candidate = Path(normalized)
    if any(part == ".." for part in candidate.parts):
        raise PermissionError("Segment '..' jest zabroniony.")

    # Inspect the lexical path before resolve(): resolving first follows symlinks
    # and can turn an explicit symlink violation into a generic containment error.
    current = root_path
    for part in candidate.parts:
        if part in ("", "."):
            continue
        current = current / part
        if current.is_symlink() or (
            os.name == "nt" and getattr(current, "is_junction", lambda: False)()
        ):
            raise PermissionError("Dostęp przez dowiązania symboliczne lub junction jest zabroniony.")

    resolved = (root_path / candidate).resolve()
    if not resolved.is_relative_to(root_path):
        raise PermissionError("Dostęp poza workspace jest zabroniony.")
    return resolved
