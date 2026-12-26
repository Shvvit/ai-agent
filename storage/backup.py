from __future__ import annotations

import os
import sqlite3
import tempfile
import re
import unicodedata
from contextlib import closing
from pathlib import Path, PurePosixPath, PureWindowsPath


class BackupError(RuntimeError):
    pass


def _readonly_uri(path: Path) -> str:
    """Build a correctly escaped SQLite file URI for paths containing URI syntax."""
    return f"{path.as_uri()}?mode=ro"


def _integrity_check(path: Path) -> None:
    try:
        with closing(sqlite3.connect(_readonly_uri(path), uri=True, timeout=10)) as db:
            result = db.execute("PRAGMA integrity_check").fetchone()
    except sqlite3.Error as exc:
        raise BackupError(f"Nie można zweryfikować bazy: {exc}") from exc
    if not result or result[0] != "ok":
        raise BackupError("Kontrola integralności SQLite nie powiodła się.")


def create_backup(database: str | Path, destination: str | Path) -> Path:
    """Create a consistent SQLite snapshot and atomically publish it at destination."""
    requested_source = Path(database).expanduser()
    requested_target = Path(destination).expanduser()
    if requested_source.is_symlink() or requested_target.is_symlink():
        raise BackupError("Źródło i cel kopii nie mogą być dowiązaniami symbolicznymi.")
    source = requested_source.resolve(strict=True)
    target = requested_target.resolve()
    if source == target:
        raise ValueError("Kopia zapasowa nie może nadpisać aktywnej bazy.")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        with closing(sqlite3.connect(_readonly_uri(source), uri=True, timeout=10)) as src:
            with closing(sqlite3.connect(temporary, timeout=10)) as dst:
                src.backup(dst)
                check = dst.execute("PRAGMA integrity_check").fetchone()
                if not check or check[0] != "ok":
                    raise BackupError("Utworzona kopia nie przeszła integrity_check.")
                dst.commit()
        os.replace(temporary, target)
        return target
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def restore_backup(backup: str | Path, database: str | Path) -> Path:
    """Validate a backup, then atomically replace the database file.

    Caller must stop all Astra processes before restore. Existing DB sidecar files are
    intentionally not manipulated; restoring while SQLite is active is unsupported.
    """
    requested_source = Path(backup).expanduser()
    requested_target = Path(database).expanduser()
    if requested_source.is_symlink() or requested_target.is_symlink():
        raise BackupError("Źródło i cel przywracania nie mogą być dowiązaniami symbolicznymi.")
    source = requested_source.resolve(strict=True)
    target = requested_target.resolve()
    if source == target:
        raise ValueError("Źródło i cel przywracania muszą być różne.")
    _integrity_check(source)
    # SQLite sidecars indicate that the target may still be open or may contain
    # uncheckpointed state. Never replace the main DB while these files exist.
    sidecars = [Path(f"{target}{suffix}") for suffix in ("-wal", "-shm", "-journal")]
    present = [sidecar.name for sidecar in sidecars if sidecar.exists()]
    if present:
        raise BackupError(
            "Przywracanie zablokowane: wykryto pliki SQLite sidecar "
            + ", ".join(present)
            + ". Zatrzymaj wszystkie procesy Astra i sprawdź bazę przed ponowieniem."
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=f".{target.name}.restore.", suffix=".tmp", dir=target.parent)
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        with closing(sqlite3.connect(_readonly_uri(source), uri=True, timeout=10)) as src:
            with closing(sqlite3.connect(temporary, timeout=10)) as dst:
                src.backup(dst)
                dst.commit()
        _integrity_check(temporary)
        os.replace(temporary, target)
        return target
    except Exception:
        temporary.unlink(missing_ok=True)
        raise



_WINDOWS_DEVICE_NAME = re.compile(
    r"^(?:con|prn|aux|nul|conin\$|conout\$|com[1-9¹²³]|lpt[1-9¹²³])$",
    re.IGNORECASE,
)


def _safe_archive_name(name: str) -> bool:
    """Reject ZIP paths unsafe or non-portable across POSIX and Windows."""
    if not isinstance(name, str) or not name or len(name) > 1024 or "\\" in name:
        return False
    if any(ord(char) < 32 or ord(char) == 127 for char in name):
        return False
    # Inspect raw segments: pathlib normalizes repeated separators and dot segments.
    raw_parts = name.split("/")
    if any(part in {"", ".", ".."} for part in raw_parts):
        return False
    for part in raw_parts:
        try:
            encoded_length = len(part.encode("utf-8"))
        except UnicodeEncodeError:
            # ZIP metadata may contain lone surrogates from hostile or malformed
            # archives. Reject them rather than leaking an encoding exception.
            return False
        if encoded_length > 255 or part.endswith((".", " ")) or ":" in part:
            return False
        device_stem = part.split(".", 1)[0].rstrip(" .")
        if _WINDOWS_DEVICE_NAME.fullmatch(device_stem):
            return False
    posix = PurePosixPath(name)
    windows = PureWindowsPath(name)
    return not posix.is_absolute() and not windows.is_absolute() and not windows.drive


def create_directory_backup(directory: str | Path, destination: str | Path) -> Path:
    """Create and verify an atomic ZIP snapshot of a bounded private directory."""
    import zipfile

    requested_source = Path(directory).expanduser()
    requested_target = Path(destination).expanduser()
    if requested_source.is_symlink():
        raise BackupError("Źródłowy katalog kopii nie może być dowiązaniem symbolicznym.")
    if requested_target.is_symlink():
        raise BackupError("Docelowy plik kopii katalogu nie może być dowiązaniem symbolicznym.")
    source = requested_source.resolve(strict=True)
    target = requested_target.resolve()
    if not source.is_dir() or target == source or source in target.parents:
        raise ValueError("Nieprawidłowe źródło lub miejsce kopii katalogu.")
    import stat

    files = []
    seen_names = set()
    total = 0
    for item in source.rglob("*"):
        metadata = item.lstat()
        if stat.S_ISLNK(metadata.st_mode):
            raise BackupError("Kopia katalogu nie obsługuje dowiązań symbolicznych.")
        if stat.S_ISDIR(metadata.st_mode):
            continue
        if not stat.S_ISREG(metadata.st_mode):
            raise BackupError("Wykryto plik specjalny w katalogu kopii.")
        size = metadata.st_size
        total += size
        if size > 5 * 1024 * 1024 or total > 500 * 1024 * 1024 or len(files) >= 1000:
            raise BackupError("Katalog kopii przekracza dozwolone limity.")
        relative = item.relative_to(source).as_posix()
        if not _safe_archive_name(relative):
            raise BackupError("Kopia katalogu zawiera niebezpieczną ścieżkę.")
        normalized_name = unicodedata.normalize("NFC", relative).casefold()
        if normalized_name in seen_names:
            raise BackupError(
                "Kopia katalogu zawiera kolizję nazw po normalizacji Unicode i wielkości liter."
            )
        seen_names.add(normalized_name)
        files.append((item, relative, size, metadata.st_dev, metadata.st_ino))
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix="." + target.name + ".", suffix=".tmp", dir=target.parent)
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for item, relative, size, device, inode in files:
                # Open the already-inspected inode rather than asking zipfile to
                # reopen a pathname that could have been swapped for a symlink.
                flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
                try:
                    descriptor = os.open(item, flags)
                except OSError as exc:
                    raise BackupError("Nie można bezpiecznie otworzyć pliku źródłowego kopii.") from exc
                with os.fdopen(descriptor, "rb") as reader:
                    opened = os.fstat(reader.fileno())
                    if (not stat.S_ISREG(opened.st_mode) or opened.st_size != size
                        or opened.st_dev != device or opened.st_ino != inode):
                        raise BackupError("Katalog źródłowy zmienił się podczas tworzenia kopii.")
                    info = zipfile.ZipInfo(relative)
                    info.compress_type = zipfile.ZIP_DEFLATED
                    written = 0
                    with archive.open(info, "w", force_zip64=True) as writer:
                        while chunk := reader.read(64 * 1024):
                            written += len(chunk)
                            if written > size or written > 5 * 1024 * 1024:
                                raise BackupError("Plik źródłowy urósł podczas tworzenia kopii.")
                            writer.write(chunk)
                    if written != size:
                        raise BackupError("Plik źródłowy zmienił rozmiar podczas tworzenia kopii.")
        with zipfile.ZipFile(temporary, "r") as archive:
            names = archive.namelist()
            if archive.testzip() is not None or len(names) != len(files):
                raise BackupError("Archiwum kopii nie przeszło weryfikacji.")
            if any(not _safe_archive_name(name) for name in names):
                raise BackupError("Archiwum kopii zawiera niebezpieczną ścieżkę.")
        # Apply restrictive permissions before publication so a chmod failure
        # cannot leave a newly published archive while reporting the operation failed.
        if os.name == "posix":
            temporary.chmod(0o600)
        os.replace(temporary, target)
        return target
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def restore_directory_backup(
    backup: str | Path,
    directory: str | Path,
    *,
    max_files: int = 1000,
    max_file_bytes: int = 5 * 1024 * 1024,
    max_total_bytes: int = 500 * 1024 * 1024,
    max_archive_bytes: int | None = None,
) -> Path:
    """Safely restore a bounded ZIP into a directory using a same-filesystem swap."""
    import shutil
    import stat
    import zipfile

    if (
        isinstance(max_files, bool) or not isinstance(max_files, int) or not 1 <= max_files <= 10000
        or isinstance(max_file_bytes, bool) or not isinstance(max_file_bytes, int)
        or not 1 <= max_file_bytes <= 50 * 1024 * 1024
        or isinstance(max_total_bytes, bool) or not isinstance(max_total_bytes, int)
        or not 1 <= max_total_bytes <= 2 * 1024 * 1024 * 1024
    ):
        raise ValueError("Nieprawidłowe limity przywracania katalogu.")
    if max_archive_bytes is None:
        max_archive_bytes = min(2 * 1024 * 1024 * 1024, max_total_bytes + 64 * 1024 * 1024)
    if (
        isinstance(max_archive_bytes, bool) or not isinstance(max_archive_bytes, int)
        or not 1 <= max_archive_bytes <= 2 * 1024 * 1024 * 1024
    ):
        raise ValueError("Nieprawidłowy limit rozmiaru archiwum.")

    requested_source = Path(backup).expanduser()
    requested_metadata = requested_source.lstat()
    if stat.S_ISLNK(requested_metadata.st_mode):
        raise BackupError("Archiwum kopii nie może być dowiązaniem symbolicznym.")
    if not stat.S_ISREG(requested_metadata.st_mode):
        raise BackupError("Archiwum kopii musi być zwykłym plikiem.")
    source = requested_source.resolve(strict=True)
    source_metadata = source.lstat()
    if (
        not stat.S_ISREG(source_metadata.st_mode)
        or source_metadata.st_dev != requested_metadata.st_dev
        or source_metadata.st_ino != requested_metadata.st_ino
    ):
        raise BackupError("Archiwum kopii zmieniło się podczas rozwiązywania ścieżki.")
    if source_metadata.st_size > max_archive_bytes:
        raise BackupError("Archiwum kopii przekracza limit rozmiaru.")

    requested_target = Path(directory).expanduser()
    if requested_target.name in {"", ".", ".."}:
        raise ValueError("Cel przywracania musi wskazywać konkretny katalog.")
    requested_target.parent.mkdir(parents=True, exist_ok=True)
    target = requested_target.parent.resolve() / requested_target.name
    if target.is_symlink() or (target.exists() and not target.is_dir()):
        raise BackupError("Cel przywracania musi być zwykłym katalogiem.")
    if target == source or target in source.parents:
        raise BackupError("Archiwum kopii nie może znajdować się wewnątrz przywracanego katalogu.")

    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix="." + target.name + ".restore-", dir=target.parent))
    previous = Path(tempfile.mkdtemp(prefix="." + target.name + ".previous-", dir=target.parent))
    previous.rmdir()
    moved_previous = False
    try:
        flags = (
            os.O_RDONLY
            | getattr(os, "O_BINARY", 0)
            | getattr(os, "O_NOFOLLOW", 0)
            | getattr(os, "O_NONBLOCK", 0)
        )
        try:
            descriptor = os.open(source, flags)
        except OSError as exc:
            raise BackupError("Nie można bezpiecznie otworzyć archiwum kopii.") from exc
        with os.fdopen(descriptor, "rb") as archive_stream:
            opened = os.fstat(archive_stream.fileno())
            if (
                not stat.S_ISREG(opened.st_mode)
                or opened.st_dev != source_metadata.st_dev
                or opened.st_ino != source_metadata.st_ino
            ):
                raise BackupError("Archiwum kopii zmieniło się podczas otwierania.")
            if opened.st_size > max_archive_bytes:
                raise BackupError("Archiwum kopii przekracza limit rozmiaru.")
            with zipfile.ZipFile(archive_stream, "r") as archive:
                infos = archive.infolist()
                if len(infos) > max_files:
                    raise BackupError("Archiwum przekracza limit liczby plików.")
                seen = set()
                total = 0
                actual_total = 0
                for info in infos:
                    name = info.filename
                    parts = PurePosixPath(name).parts
                    mode = (info.external_attr >> 16) & 0xFFFF
                    if (not _safe_archive_name(name) or info.is_dir()
                        or stat.S_ISLNK(mode) or stat.S_IFMT(mode) not in (0, stat.S_IFREG)):
                        raise BackupError("Archiwum zawiera niedozwoloną ścieżkę lub typ pliku.")
                    normalized_name = unicodedata.normalize("NFC", name).casefold()
                    if normalized_name in seen:
                        raise BackupError("Archiwum zawiera zduplikowane ścieżki.")
                    seen.add(normalized_name)
                    if info.flag_bits & 0x1 or info.file_size > max_file_bytes:
                        raise BackupError("Archiwum zawiera zaszyfrowany lub zbyt duży plik.")
                    total += info.file_size
                    if total > max_total_bytes:
                        raise BackupError("Archiwum przekracza limit całkowitego rozmiaru.")
                    output = staging.joinpath(*parts)
                    output.parent.mkdir(parents=True, exist_ok=True)
                    written = 0
                    with archive.open(info, "r") as reader, output.open("xb") as writer:
                        while chunk := reader.read(64 * 1024):
                            written += len(chunk)
                            actual_total += len(chunk)
                            if actual_total > max_total_bytes:
                                raise BackupError("Rozpakowane archiwum przekracza limit całkowitego rozmiaru.")
                            if written > max_file_bytes or written > info.file_size:
                                raise BackupError("Rozpakowany plik przekracza zadeklarowany rozmiar.")
                            writer.write(chunk)
                    if written != info.file_size:
                        raise BackupError("Rozmiar pliku w archiwum jest niezgodny.")
                    if os.name == "posix":
                        output.chmod(0o600)
            after_read = os.fstat(archive_stream.fileno())
            if (
                after_read.st_size != opened.st_size
                or after_read.st_mtime_ns != opened.st_mtime_ns
                or after_read.st_dev != opened.st_dev
                or after_read.st_ino != opened.st_ino
            ):
                raise BackupError("Archiwum kopii zmieniło się podczas odczytu.")

        # Set directory permissions before swapping it into place. A permission
        # failure must leave the previous destination untouched.
        if os.name == "posix":
            staging.chmod(0o700)
        if target.exists():
            os.replace(target, previous)
            moved_previous = True
        try:
            os.replace(staging, target)
        except Exception:
            if moved_previous:
                os.replace(previous, target)
                moved_previous = False
            raise
        if moved_previous:
            shutil.rmtree(previous)
        return target
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
