from __future__ import annotations

import os
import tempfile
from pathlib import Path

from tools.path_security import resolve_workspace_path


class FileManager:
    """Workspace-only UTF-8 file access with bounded file sizes and atomic writes."""

    def __init__(self, workspace: str | Path = "workspace", *, max_file_bytes: int = 2_000_000) -> None:
        if not 1 <= max_file_bytes <= 50_000_000:
            raise ValueError("max_file_bytes musi wynosić 1–50 MB.")
        self.workspace = Path(workspace).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.max_file_bytes = max_file_bytes

    def _safe_path(self, relative_path: str) -> Path:
        return resolve_workspace_path(self.workspace, relative_path)

    def write_file(self, relative_path: str, content: str) -> str:
        if not isinstance(content, str):
            raise TypeError("Treść pliku musi być tekstem.")
        encoded = content.encode("utf-8")
        if len(encoded) > self.max_file_bytes:
            raise ValueError(f"Plik przekracza limit {self.max_file_bytes} bajtów.")
        path = self._safe_path(relative_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        # Revalidate after directory creation; publish complete content atomically.
        path = self._safe_path(relative_path)
        fd, temporary_name = tempfile.mkstemp(prefix=".astra-", suffix=".tmp", dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_name, path)
        except Exception:
            Path(temporary_name).unlink(missing_ok=True)
            raise
        return f"Zapisano plik: {relative_path}"

    def read_file(self, relative_path: str) -> str:
        path = self._safe_path(relative_path)
        if not path.is_file():
            raise FileNotFoundError(f"Nie znaleziono pliku: {relative_path}")
        if path.stat().st_size > self.max_file_bytes:
            raise ValueError(f"Plik przekracza limit {self.max_file_bytes} bajtów.")
        with path.open("rb") as stream:
            data = stream.read(self.max_file_bytes + 1)
        if len(data) > self.max_file_bytes:
            raise ValueError(f"Plik przekracza limit {self.max_file_bytes} bajtów.")
        return data.decode("utf-8")
