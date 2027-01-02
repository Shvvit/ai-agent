from __future__ import annotations

import errno
import os
import secrets
import stat
import tempfile
from pathlib import Path

from tools.path_security import resolve_workspace_path
from tools.windows_file_manager import WindowsWorkspaceAccess


_SENSITIVE_DIRECTORIES = {".git", ".ssh", ".aws", ".azure", ".kube", ".gnupg"}
_SENSITIVE_NAMES = {
    ".netrc", ".npmrc", ".pypirc", ".git-credentials", "credentials.json",
    "secrets.json", "token.json", "id_rsa", "id_ed25519",
}
_SAFE_ENV_TEMPLATES = {".env.example", ".env.sample", ".env.template"}
_SENSITIVE_SUFFIXES = {".pem", ".key", ".p12", ".pfx", ".jks", ".kdbx", ".db", ".sqlite", ".sqlite3", ".db-wal", ".db-shm"}


class FileManager:
    """Workspace-only UTF-8 file access with bounded I/O and atomic writes.

    POSIX operations are anchored to directory descriptors and use O_NOFOLLOW.
    Windows operations pin directory handles, reject reparse points, and use
    handle-relative atomic replacement for writes.
    """

    def __init__(self, workspace: str | Path = "workspace", *, max_file_bytes: int = 2_000_000) -> None:
        if isinstance(max_file_bytes, bool) or not isinstance(max_file_bytes, int) or not 1 <= max_file_bytes <= 50_000_000:
            raise ValueError("max_file_bytes musi wynosić 1–50 MB.")
        self.workspace = Path(workspace).expanduser().resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.max_file_bytes = max_file_bytes
        self._windows_access = WindowsWorkspaceAccess(self.workspace, max_file_bytes) if os.name == "nt" else None
        self._descriptor_io = (
            os.name == "posix"
            and hasattr(os, "O_NOFOLLOW")
            and os.open in os.supports_dir_fd
            and os.mkdir in os.supports_dir_fd
            and os.stat in os.supports_dir_fd
            and os.rename in os.supports_dir_fd
            and os.listdir in os.supports_fd
        )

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

    @staticmethod
    def _parts(relative_path: str) -> tuple[str, ...]:
        normalized = relative_path.replace("\\", "/")
        return tuple(part for part in Path(normalized).parts if part not in {"", "."})

    def _open_parent_fd(self, parts: tuple[str, ...], *, create: bool = False) -> int:
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | os.O_NOFOLLOW
        current = os.open(self.workspace, flags)
        try:
            for part in parts[:-1]:
                try:
                    next_fd = os.open(part, flags, dir_fd=current)
                except FileNotFoundError:
                    if not create:
                        raise
                    try:
                        os.mkdir(part, 0o700, dir_fd=current)
                    except FileExistsError:
                        pass
                    try:
                        next_fd = os.open(part, flags, dir_fd=current)
                    except OSError as exc:
                        self._translate_symlink_error(exc)
                except OSError as exc:
                    self._translate_symlink_error(exc)
                os.close(current)
                current = next_fd
            return current
        except Exception:
            os.close(current)
            raise

    @staticmethod
    def _translate_symlink_error(exc: OSError) -> None:
        if exc.errno in {errno.ELOOP, errno.ENOTDIR}:
            raise PermissionError("Dostęp przez dowiązania symboliczne lub pliki niebędące katalogami jest zabroniony.") from exc
        raise exc

    def list_files(self, relative_path: str = ".", *, limit: int = 100) -> dict[str, object]:
        if not isinstance(relative_path, str) or len(relative_path) > 300:
            raise ValueError("Ścieżka katalogu musi być tekstem o długości do 300 znaków.")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 200:
            raise ValueError("limit musi mieścić się w zakresie 1–200.")
        normalized = relative_path.strip() or "."
        if normalized == ".":
            target = self.workspace
            parts: tuple[str, ...] = ()
        else:
            target = self._safe_path(normalized)
            parts = self._parts(normalized)
        if self._windows_access is not None:
            entries, truncated = self._windows_access.list_files(parts, limit=limit, scan_limit=max(1000, limit * 5))
        elif self._descriptor_io:
            flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | os.O_NOFOLLOW
            fd = os.open(self.workspace, flags)
            try:
                for part in parts:
                    try:
                        next_fd = os.open(part, flags, dir_fd=fd)
                    except OSError as exc:
                        self._translate_symlink_error(exc)
                    os.close(fd)
                    fd = next_fd
                names = os.listdir(fd)
                entries: list[dict[str, object]] = []
                scanned = 0
                truncated = False
                for name in names:
                    scanned += 1
                    if scanned > max(1000, limit * 5):
                        truncated = True
                        break
                    child_path = f"{normalized.rstrip('/')}/{name}" if normalized != "." else name
                    if self._is_sensitive_path(child_path):
                        continue
                    try:
                        info = os.stat(name, dir_fd=fd, follow_symlinks=False)
                    except OSError:
                        continue
                    if stat.S_ISREG(info.st_mode):
                        entries.append({"name": name, "type": "file", "size_bytes": info.st_size})
                    elif stat.S_ISDIR(info.st_mode):
                        entries.append({"name": name, "type": "directory", "size_bytes": None})
                    if len(entries) >= limit:
                        truncated = True
                        break
            finally:
                os.close(fd)
        else:
            if not target.is_dir():
                raise NotADirectoryError("Wskazana ścieżka nie jest katalogiem workspace.")
            entries = []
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
        entries = [
            item for item in entries
            if not self._is_sensitive_path(
                f"{normalized.rstrip('/')}/{item['name']}" if normalized != "." else str(item["name"])
            )
        ]
        entries.sort(key=lambda item: str(item["name"]).casefold())
        return {"path": normalized, "entries": entries, "truncated": truncated}

    def write_file(self, relative_path: str, content: str) -> str:
        if not isinstance(content, str):
            raise TypeError("Treść pliku musi być tekstem.")
        encoded = content.encode("utf-8")
        if len(encoded) > self.max_file_bytes:
            raise ValueError(f"Plik przekracza limit {self.max_file_bytes} bajtów.")
        path = self._safe_path(relative_path)
        parts = self._parts(relative_path)
        if not parts:
            raise ValueError("Ścieżka musi wskazywać plik wewnątrz workspace.")
        if self._windows_access is not None:
            self._windows_access.write_bytes(parts, encoded)
        elif self._descriptor_io:
            parent_fd = self._open_parent_fd(parts, create=True)
            temporary_name = f".astra-{secrets.token_hex(16)}.tmp"
            fd = -1
            try:
                try:
                    existing = os.stat(parts[-1], dir_fd=parent_fd, follow_symlinks=False)
                except FileNotFoundError:
                    existing = None
                if existing is not None and not stat.S_ISREG(existing.st_mode):
                    raise PermissionError("Zapis jest dozwolony wyłącznie do zwykłych plików; symlinki i pliki specjalne są zabronione.")
                fd = os.open(
                    temporary_name,
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                    0o600,
                    dir_fd=parent_fd,
                )
                with os.fdopen(fd, "wb") as stream:
                    fd = -1
                    stream.write(encoded)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary_name, parts[-1], src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
                os.fsync(parent_fd)
            except Exception:
                if fd >= 0:
                    os.close(fd)
                try:
                    os.unlink(temporary_name, dir_fd=parent_fd)
                except FileNotFoundError:
                    pass
                raise
            finally:
                os.close(parent_fd)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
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
        parts = self._parts(relative_path)
        if not parts:
            raise IsADirectoryError("Ścieżka wskazuje katalog workspace.")
        if self._windows_access is not None:
            data = self._windows_access.read_bytes(parts)
        elif self._descriptor_io:
            parent_fd = self._open_parent_fd(parts)
            try:
                try:
                    fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_NONBLOCK", 0), dir_fd=parent_fd)
                except OSError as exc:
                    self._translate_symlink_error(exc)
                try:
                    info = os.fstat(fd)
                    if not stat.S_ISREG(info.st_mode):
                        raise PermissionError("Dozwolony jest wyłącznie odczyt zwykłych plików.")
                    if info.st_size > self.max_file_bytes:
                        raise ValueError(f"Plik przekracza limit {self.max_file_bytes} bajtów.")
                    chunks = bytearray()
                    while len(chunks) <= self.max_file_bytes:
                        chunk = os.read(fd, min(65_536, self.max_file_bytes + 1 - len(chunks)))
                        if not chunk:
                            break
                        chunks.extend(chunk)
                    if len(chunks) > self.max_file_bytes:
                        raise ValueError(f"Plik przekracza limit {self.max_file_bytes} bajtów.")
                    data = bytes(chunks)
                finally:
                    os.close(fd)
            finally:
                os.close(parent_fd)
        else:
            if not path.is_file():
                raise FileNotFoundError(f"Nie znaleziono pliku: {relative_path}")
            if path.stat().st_size > self.max_file_bytes:
                raise ValueError(f"Plik przekracza limit {self.max_file_bytes} bajtów.")
            with path.open("rb") as stream:
                data = stream.read(self.max_file_bytes + 1)
            if len(data) > self.max_file_bytes:
                raise ValueError(f"Plik przekracza limit {self.max_file_bytes} bajtów.")
        return data.decode("utf-8")
