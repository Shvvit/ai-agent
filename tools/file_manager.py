from __future__ import annotations

from pathlib import Path

from tools.path_security import resolve_workspace_path


class FileManager:
    """Obsługuje pliki wyłącznie wewnątrz katalogu workspace."""

    def __init__(self, workspace: str | Path = "workspace") -> None:
        self.workspace = Path(workspace).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, relative_path: str) -> Path:
        return resolve_workspace_path(self.workspace, relative_path)

    def write_file(self, relative_path: str, content: str) -> str:
        if not isinstance(content, str):
            raise TypeError("Treść pliku musi być tekstem.")
        path = self._safe_path(relative_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return f"Zapisano plik: {relative_path}"

    def read_file(self, relative_path: str) -> str:
        path = self._safe_path(relative_path)
        if not path.is_file():
            raise FileNotFoundError(f"Nie znaleziono pliku: {relative_path}")
        return path.read_text(encoding="utf-8")
