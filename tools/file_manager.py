from __future__ import annotations

import os
import tempfile
from pathlib import Path

from tools.path_security import resolve_workspace_path


_SENSITIVE_DIRECTORIES = {".git", ".ssh", ".aws", ".azure", ".kube", ".gnupg"}
_SENSITIVE_NAMES = {
    ".netrc", ".npmrc", ".pypirc", ".git-credentials", "credentials.json",
    "secrets.json", "token.json", "id_rsa", "id_ed25519",
}
_SAFE_ENV_TEMPLATES = {".env.example", ".env.sample", ".env.template"}
_SENSITIVE_SUFFIXES = {".pem", ".key", ".p12", ".pfx", ".jks", ".kdbx", ".db", ".sqlite", ".sqlite3", ".db-wal", ".db-shm"}


class FileManager:
    """Workspace-only UTF-8 file access with bounded file sizes and atomic writes."""

    def __init__(self, workspace: str | Path = "workspace", *, max_file_bytes: int = 2_000_000) -> None:
        if not 1 <= max_file_bytes <= 50_000_000:
            raise ValueError("max_file_bytes musi wynosić 1–50 MB.")
        self.workspace = Path(workspace).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.max_file_bytes = max_file_bytes

    @staticmethod
    def _is_sensitive_path(relative_path: str) -> bool:
        normalized = relative_path.replace(chr(92), "/")
        parts = [part.lower() for part in Path(normalized).parts if part not in {"", "."}]
        if not parts:
            return False
        if any(part in _SENSITIVE_DIRECTORIES for part in parts):
            return True
        name = parts[-1]
        if name in _SAFE_ENV_TEMPLATES:
            return False
        if name == ".env" or name.startswith(".env."):
            return True
        if name in _SENSITIVE_NAMES:
            return True
        return any(name.endswith(suffix) for suffix in _SENSITIVE_SUFFIXES)

    def _safe_path(self, relative_path: str) -> Path:
        path = resolve_workspace_path(self.workspace, relative_path)
        if self._is_sensitive_path(relative_path):
            raise PermissionError("Dostęp do plików zawierających sekrety lub dane lokalne jest zablokowany.")
        return path

    def list_files(self, relative_path: str = ".", *, limit: int = 100) -> dict[str, object]:
        if not isinstance(relative_path, str) or len(relative_path) > 300:
            raise ValueError("Ścieżka katalogu musi być tekstem o długości do 300 znaków.")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 200:
            raise ValueError("limit musi mieścić się w zakresie 1–200.")
        normalized = relative_path.strip() or "."
        target = self.workspace if normalized == "." else self._safe_path(normalized)
        if not target.is_dir():
            raise NotADirectoryError("Wskazana ścieżka nie jest katalogiem workspace.")
        entries: list[dict[str, object]] = []
        scanned = 0
        truncated = False
        with os.scandir(target) as iterator:
            for entry in iterator:
                scanned += 1
                if scanned > max(1000, limit * 5):
                    truncated = True
                    break
                child_path = f"{normalized.rstrip('/')}/{entry.name}" if normalized != "." else entry.name
                if entry.is_symlink() or self._is_sensitive_path(child_path):
                    continue
                try:
                    if entry.is_file(follow_symlinks=False):
                        entries.append({"name": entry.name, "type": "file", "size_bytes": entry.stat(follow_symlinks=False).st_size})
                    elif entry.is_dir(follow_symlinks=False):
                        entries.append({"name": entry.name, "type": "directory", "size_bytes": None})
                except OSError:
                    continue
                if len(entries) >= limit:
                    truncated = True
                    break
        entries.sort(key=lambda item: str(item["name"]).casefold())
        return {"path": normalized, "entries": entries, "truncated": truncated}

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
