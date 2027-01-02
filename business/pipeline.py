from __future__ import annotations

import csv
import errno
import hashlib
import html
import ipaddress
import io
import json
import os
import re
import sqlite3
import stat
import tempfile
import threading
import uuid
import zipfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from tools.path_security import resolve_workspace_path
from business.static_application import render_static_application


_PRODUCT_STATES = {"idea": "scoped", "scoped": "building", "building": "qa", "qa": "ready", "ready": "delivered"}
_LEAD_STATES = {"new", "qualified", "proposal", "won", "lost"}
_MAX_ASSET_DIRECTORIES = 512
_MAX_ASSET_DEPTH = 16
_MAX_ASSET_ENTRIES = 640


def _has_forbidden_controls(value: str) -> bool:
    return any(ord(char) < 32 or ord(char) == 127 for char in value)


def _read_bounded_regular_file_windows(path: Path, maximum: int, label: str,
                                       allowed_root: Path, trusted_root: Path) -> bytes:
    """Pin workspace/product directory handles and a non-reparse file handle on Windows."""
    import ctypes
    import msvcrt
    import ntpath
    from ctypes import wintypes

    class _BY_HANDLE_FILE_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("dwFileAttributes", wintypes.DWORD),
            ("ftCreationTime", wintypes.FILETIME),
            ("ftLastAccessTime", wintypes.FILETIME),
            ("ftLastWriteTime", wintypes.FILETIME),
            ("dwVolumeSerialNumber", wintypes.DWORD),
            ("nFileSizeHigh", wintypes.DWORD),
            ("nFileSizeLow", wintypes.DWORD),
            ("nNumberOfLinks", wintypes.DWORD),
            ("nFileIndexHigh", wintypes.DWORD),
            ("nFileIndexLow", wintypes.DWORD),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    create_file = kernel32.CreateFileW
    create_file.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                            wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    create_file.restype = wintypes.HANDLE
    get_info = kernel32.GetFileInformationByHandle
    get_info.argtypes = [wintypes.HANDLE, ctypes.POINTER(_BY_HANDLE_FILE_INFORMATION)]
    get_info.restype = wintypes.BOOL
    get_final_path = kernel32.GetFinalPathNameByHandleW
    get_final_path.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
    get_final_path.restype = wintypes.DWORD
    close_handle = kernel32.CloseHandle
    close_handle.argtypes = [wintypes.HANDLE]
    close_handle.restype = wintypes.BOOL

    generic_read = 0x80000000
    file_read_attributes = 0x00000080
    share_all = 0x00000001 | 0x00000002 | 0x00000004
    share_read = 0x00000001
    open_existing = 3
    open_reparse_point = 0x00200000
    backup_semantics = 0x02000000
    sequential_scan = 0x08000000
    file_attribute_directory = 0x00000010
    file_attribute_reparse_point = 0x00000400
    invalid_handle = ctypes.c_void_p(-1).value

    def query(handle):
        info = _BY_HANDLE_FILE_INFORMATION()
        if not get_info(handle, ctypes.byref(info)):
            raise OSError(ctypes.get_last_error(), "GetFileInformationByHandle failed")
        return info

    def final_path(handle):
        buffer = ctypes.create_unicode_buffer(32768)
        length = get_final_path(handle, buffer, len(buffer), 0)
        if length == 0 or length >= len(buffer):
            raise OSError(ctypes.get_last_error(), "GetFinalPathNameByHandleW failed")
        value = buffer.value
        if value.startswith("\\\\?\\UNC\\"):
            value = "\\\\" + value[8:]
        elif value.startswith("\\\\?\\"):
            value = value[4:]
        return ntpath.normcase(ntpath.normpath(value))

    def contained(parent, child):
        try:
            return ntpath.commonpath((parent, child)) == parent and child != parent
        except ValueError:
            return False

    def open_directory(directory):
        handle = create_file(
            str(directory), file_read_attributes, share_all, None, open_existing,
            open_reparse_point | backup_semantics, None,
        )
        if handle == invalid_handle:
            raise OSError(ctypes.get_last_error(), "CreateFileW directory failed")
        try:
            info = query(handle)
            if info.dwFileAttributes & file_attribute_reparse_point:
                raise PermissionError("Katalog bazowy wskazuje na punkt ponownej analizy.")
            if not info.dwFileAttributes & file_attribute_directory:
                raise ValueError("Katalog bazowy nie jest katalogiem.")
            return handle, final_path(handle)
        except BaseException:
            close_handle(handle)
            raise

    trusted_handle = product_handle = file_handle = None
    descriptor = None
    try:
        trusted_handle, trusted_path = open_directory(trusted_root)
        product_handle, product_path = open_directory(allowed_root)
        if product_path != trusted_path and not contained(trusted_path, product_path):
            raise PermissionError(f"Katalog produktu {label} wskazuje poza workspace.")
        file_handle = create_file(
            str(path), generic_read, share_read, None, open_existing,
            open_reparse_point | sequential_scan, None,
        )
        if file_handle == invalid_handle:
            raise OSError(ctypes.get_last_error(), "CreateFileW file failed")
        before = query(file_handle)
        if before.dwFileAttributes & file_attribute_reparse_point:
            raise PermissionError(f"{label.capitalize()} wskazuje na punkt ponownej analizy.")
        if before.dwFileAttributes & file_attribute_directory:
            raise ValueError(f"{label.capitalize()} nie jest zwykłym plikiem.")
        if before.nNumberOfLinks != 1:
            raise PermissionError(f"{label.capitalize()} nie może mieć wielu dowiązań.")
        size = (before.nFileSizeHigh << 32) | before.nFileSizeLow
        if size <= 0 or size > maximum:
            raise ValueError(f"{label.capitalize()} przekracza dozwolony rozmiar.")
        if not contained(product_path, final_path(file_handle)):
            raise PermissionError(f"{label.capitalize()} wskazuje poza katalog produktu.")
        descriptor = msvcrt.open_osfhandle(file_handle, os.O_RDONLY | os.O_BINARY)
        file_handle = None
        with os.fdopen(descriptor, "rb") as stream:
            descriptor = None
            pinned = msvcrt.get_osfhandle(stream.fileno())
            opened = query(pinned)
            identity = lambda info: (
                info.dwVolumeSerialNumber, info.nFileIndexHigh, info.nFileIndexLow,
                info.nFileSizeHigh, info.nFileSizeLow,
                info.ftLastWriteTime.dwHighDateTime, info.ftLastWriteTime.dwLowDateTime,
                info.dwFileAttributes,
            )
            if identity(before) != identity(opened):
                raise ValueError(f"{label.capitalize()} zmienił się podczas otwierania.")
            content = stream.read(maximum + 1)
            after = query(pinned)
            if len(content) != size or len(content) > maximum or identity(opened) != identity(after):
                raise ValueError(f"{label.capitalize()} zmienił się podczas odczytu.")
            if final_path(trusted_handle) != trusted_path or final_path(product_handle) != product_path:
                raise ValueError(f"Katalog bazowy {label} zmienił się podczas odczytu.")
            if not contained(product_path, final_path(pinned)):
                raise PermissionError(f"{label.capitalize()} zmienił położenie poza katalog produktu.")
            return content
    except FileNotFoundError as exc:
        raise ValueError(f"{label.capitalize()} nie istnieje.") from exc
    except PermissionError:
        raise
    except OSError as exc:
        raise ValueError(f"Nie można bezpiecznie odczytać pliku: {label}.") from exc
    finally:
        if descriptor is not None:
            os.close(descriptor)
        for handle in (file_handle, product_handle, trusted_handle):
            if handle not in (None, invalid_handle):
                close_handle(handle)


def _read_bounded_regular_file(path: Path, maximum: int, label: str, *, allowed_root: Path | None = None, trusted_root: Path | None = None) -> bytes:
    """Read one bounded regular file; Windows pins a handle and verifies final-path containment."""
    if os.name == "nt":
        if allowed_root is None or trusted_root is None:
            raise ValueError("Odczyt pliku Windows wymaga katalogu produktu i zaufanego workspace.")
        return _read_bounded_regular_file_windows(path, maximum, label, allowed_root, trusted_root)
    try:
        before = path.lstat()
        if stat.S_ISLNK(before.st_mode):
            raise PermissionError(f"{label.capitalize()} nie może być dowiązaniem symbolicznym.")
        if not stat.S_ISREG(before.st_mode):
            raise ValueError(f"{label.capitalize()} nie jest zwykłym plikiem.")
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        descriptor = os.open(path, flags)
        with os.fdopen(descriptor, "rb") as stream:
            opened = os.fstat(stream.fileno())
            if not stat.S_ISREG(opened.st_mode):
                raise ValueError(f"{label.capitalize()} nie jest zwykłym plikiem.")
            if getattr(opened, "st_nlink", 1) != 1:
                raise PermissionError(f"{label.capitalize()} nie może mieć wielu dowiązań.")
            if (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino):
                raise ValueError(f"{label.capitalize()} zmienił się podczas otwierania.")
            if opened.st_size <= 0 or opened.st_size > maximum:
                raise ValueError(f"{label.capitalize()} przekracza dozwolony rozmiar.")
            content = stream.read(maximum + 1)
            after = os.fstat(stream.fileno())
            if (
                len(content) != opened.st_size
                or len(content) > maximum
                or (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns)
                != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
            ):
                raise ValueError(f"{label.capitalize()} zmienił się podczas odczytu.")
            return content
    except FileNotFoundError as exc:
        raise ValueError(f"{label.capitalize()} nie istnieje.") from exc
    except PermissionError:
        raise
    except OSError as exc:
        raise ValueError(f"Nie można bezpiecznie odczytać pliku: {label}.") from exc


def _read_bounded_regular_file_at(directory_fd: int, name: str, maximum: int, label: str, expected: os.stat_result) -> bytes:
    """Read a child through its already-open parent directory descriptor."""
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    try:
        descriptor = os.open(name, flags, dir_fd=directory_fd)
        with os.fdopen(descriptor, "rb") as stream:
            opened = os.fstat(stream.fileno())
            if not stat.S_ISREG(opened.st_mode):
                raise ValueError(f"{label.capitalize()} nie jest zwykłym plikiem.")
            if getattr(opened, "st_nlink", 1) != 1:
                raise PermissionError(f"{label.capitalize()} nie może mieć wielu dowiązań.")
            if (expected.st_dev, expected.st_ino) != (opened.st_dev, opened.st_ino):
                raise ValueError(f"{label.capitalize()} zmienił się podczas otwierania.")
            if opened.st_size <= 0 or opened.st_size > maximum:
                raise ValueError(f"{label.capitalize()} przekracza dozwolony rozmiar.")
            content = stream.read(maximum + 1)
            after = os.fstat(stream.fileno())
            if (
                len(content) != opened.st_size
                or len(content) > maximum
                or (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns)
                != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
            ):
                raise ValueError(f"{label.capitalize()} zmienił się podczas odczytu.")
            return content
    except FileNotFoundError as exc:
        raise ValueError(f"{label.capitalize()} nie istnieje.") from exc
    except PermissionError:
        raise
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise PermissionError(f"{label.capitalize()} nie może być dowiązaniem symbolicznym.") from exc
        raise ValueError(f"Nie można bezpiecznie odczytać pliku: {label}.") from exc


def _open_child_directory(parent_fd: int, name: str, label: str) -> int:
    """Open a directory relative to a pinned parent without following symlinks."""
    try:
        before = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        if stat.S_ISLNK(before.st_mode):
            raise PermissionError(f"{label.capitalize()} nie może być dowiązaniem symbolicznym.")
        if not stat.S_ISDIR(before.st_mode):
            raise ValueError(f"{label.capitalize()} nie jest katalogiem.")
        descriptor = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent_fd)
        try:
            opened = os.fstat(descriptor)
            if not stat.S_ISDIR(opened.st_mode) or (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino):
                raise ValueError(f"{label.capitalize()} zmienił się podczas otwierania.")
            return descriptor
        except BaseException:
            os.close(descriptor)
            raise
    except PermissionError:
        raise
    except (FileNotFoundError, NotADirectoryError) as exc:
        raise ValueError(f"Nie można bezpiecznie otworzyć katalogu: {label}.") from exc
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise PermissionError(f"{label.capitalize()} nie może być dowiązaniem symbolicznym.") from exc
        raise ValueError(f"Nie można bezpiecznie otworzyć katalogu: {label}.") from exc


def _iter_bounded_asset_files_path(asset_root: Path, product_root: Path):
    """Compatibility traversal for platforms without descriptor-relative no-follow support."""
    pending: list[tuple[Path, int]] = [(asset_root, 0)]
    visited_directories = 1
    visited_entries = 0
    while pending:
        directory, depth = pending.pop()
        if depth > _MAX_ASSET_DEPTH:
            raise ValueError(f"Katalog assets przekracza maksymalną głębokość {_MAX_ASSET_DEPTH}.")
        if directory.is_symlink() or (os.name == "nt" and getattr(directory, "is_junction", lambda: False)()):
            raise PermissionError("Katalog assets nie może być dowiązaniem symbolicznym.")
        try:
            with os.scandir(directory) as iterator:
                entries = []
                for entry in iterator:
                    visited_entries += 1
                    if visited_entries > _MAX_ASSET_ENTRIES:
                        raise ValueError(f"Drzewo assets przekracza limit {_MAX_ASSET_ENTRIES} wpisów.")
                    entries.append(entry)
                entries.sort(key=lambda entry: (entry.name.casefold(), entry.name), reverse=True)
        except OSError as exc:
            raise ValueError("Nie można bezpiecznie odczytać katalogu assets.") from exc
        for entry in entries:
            try:
                mode = entry.stat(follow_symlinks=False).st_mode
            except OSError as exc:
                raise ValueError("Nie można sprawdzić zasobu produktu.") from exc
            candidate = Path(entry.path)
            if candidate.is_symlink() or (os.name == "nt" and getattr(candidate, "is_junction", lambda: False)()):
                raise PermissionError("Zasoby produktu nie mogą zawierać dowiązań symbolicznych ani punktów ponownej analizy.")
            if stat.S_ISLNK(mode):
                raise PermissionError("Zasoby produktu nie mogą zawierać dowiązań symbolicznych.")
            if stat.S_ISDIR(mode):
                next_depth = depth + 1
                if next_depth > _MAX_ASSET_DEPTH:
                    raise ValueError(f"Katalog assets przekracza maksymalną głębokość {_MAX_ASSET_DEPTH}.")
                visited_directories += 1
                if visited_directories > _MAX_ASSET_DIRECTORIES:
                    raise ValueError(f"Katalog assets przekracza limit {_MAX_ASSET_DIRECTORIES} katalogów.")
                pending.append((candidate, next_depth))
            elif stat.S_ISREG(mode):
                relative = candidate.relative_to(product_root).as_posix()
                if len(relative) > 240:
                    raise ValueError("Ścieżka zasobu przekracza limit 240 znaków.")
                content = _read_bounded_regular_file(candidate, 2 * 1024 * 1024, "zasób produktu", allowed_root=product_root, trusted_root=product_root.parent.parent)
                yield relative, content
            else:
                raise ValueError("Katalog assets zawiera obiekt niebędący zwykłym plikiem.")


def _iter_bounded_asset_files_windows(asset_root: Path, product_root: Path):
    """Enumerate Windows assets through pinned directory handles, never path-based scandir."""
    import ctypes
    import ntpath
    from ctypes import wintypes

    class FILE_ID_BOTH_DIR_INFO(ctypes.Structure):
        _fields_ = [
            ("NextEntryOffset", wintypes.DWORD),
            ("FileIndex", wintypes.DWORD),
            ("CreationTime", ctypes.c_longlong),
            ("LastAccessTime", ctypes.c_longlong),
            ("LastWriteTime", ctypes.c_longlong),
            ("ChangeTime", ctypes.c_longlong),
            ("EndOfFile", ctypes.c_longlong),
            ("AllocationSize", ctypes.c_longlong),
            ("FileAttributes", wintypes.DWORD),
            ("FileNameLength", wintypes.DWORD),
            ("EaSize", wintypes.DWORD),
            ("ShortNameLength", ctypes.c_byte),
            ("ShortName", ctypes.c_uint16 * 12),
            ("FileId", ctypes.c_longlong),
            ("FileName", ctypes.c_uint16 * 1),
        ]
    if FILE_ID_BOTH_DIR_INFO.FileName.offset != 104:
        raise RuntimeError("Unsupported Windows FILE_ID_BOTH_DIR_INFO layout.")

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    create_file = kernel32.CreateFileW
    create_file.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    create_file.restype = wintypes.HANDLE
    get_info = kernel32.GetFileInformationByHandle
    get_info.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    get_info.restype = wintypes.BOOL
    get_info_ex = kernel32.GetFileInformationByHandleEx
    get_info_ex.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    get_info_ex.restype = wintypes.BOOL
    get_final_path = kernel32.GetFinalPathNameByHandleW
    get_final_path.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
    get_final_path.restype = wintypes.DWORD
    close_handle = kernel32.CloseHandle
    close_handle.argtypes = [wintypes.HANDLE]
    close_handle.restype = wintypes.BOOL

    INVALID_HANDLE = ctypes.c_void_p(-1).value
    FILE_LIST_DIRECTORY = 0x00000001
    FILE_READ_ATTRIBUTES = 0x00000080
    FILE_SHARE_READ = 0x00000001
    FILE_SHARE_WRITE = 0x00000002
    OPEN_EXISTING = 3
    FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
    FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
    FILE_ATTRIBUTE_DIRECTORY = 0x00000010
    FILE_ATTRIBUTE_REPARSE_POINT = 0x00000400
    FILE_ATTRIBUTE_DEVICE = 0x00000040
    FILE_ID_BOTH_DIRECTORY_INFO_CLASS = 10
    FILE_ID_BOTH_DIRECTORY_RESTART_INFO_CLASS = 11
    ERROR_NO_MORE_FILES = 18
    ERROR_FILE_NOT_FOUND = 2
    ERROR_MORE_DATA = 234
    WINDOWS_RESERVED_NAMES = {
        "con", "prn", "aux", "nul",
        *(f"com{i}" for i in range(1, 10)),
        *(f"lpt{i}" for i in range(1, 10)),
        "com¹", "com²", "com³", "lpt¹", "lpt²", "lpt³",
    }

    def win_path(path: Path) -> str:
        value = str(path.absolute())
        if value.startswith("\\\\?\\") or value.startswith("\\\\.\\"):
            return value
        if value.startswith("\\\\"):
            return "\\\\?\\UNC\\" + value.lstrip("\\")
        return "\\\\?\\" + value

    def final_path(handle) -> str:
        buffer = ctypes.create_unicode_buffer(32768)
        length = get_final_path(handle, buffer, len(buffer), 0)
        if not length or length >= len(buffer):
            raise OSError(ctypes.get_last_error(), "GetFinalPathNameByHandleW failed")
        value = buffer.value
        if value.startswith("\\\\?\\UNC\\"):
            value = "\\\\" + value[8:]
        elif value.startswith("\\\\?\\"):
            value = value[4:]
        return ntpath.normcase(ntpath.normpath(value))

    def open_directory(path: Path, expected_parent: str | None, name: str):
        handle = create_file(
            win_path(path), FILE_LIST_DIRECTORY | FILE_READ_ATTRIBUTES,
            FILE_SHARE_READ | FILE_SHARE_WRITE, None, OPEN_EXISTING,
            FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_BACKUP_SEMANTICS, None,
        )
        if handle == INVALID_HANDLE:
            raise ValueError(f"Nie można bezpiecznie otworzyć katalogu Windows: {name}.")
        try:
            class _INFO(ctypes.Structure):
                _fields_ = [
                    ("dwFileAttributes", wintypes.DWORD),
                    ("ftCreationTime", wintypes.FILETIME),
                    ("ftLastAccessTime", wintypes.FILETIME),
                    ("ftLastWriteTime", wintypes.FILETIME),
                    ("dwVolumeSerialNumber", wintypes.DWORD),
                    ("nFileSizeHigh", wintypes.DWORD),
                    ("nFileSizeLow", wintypes.DWORD),
                    ("nNumberOfLinks", wintypes.DWORD),
                    ("nFileIndexHigh", wintypes.DWORD),
                    ("nFileIndexLow", wintypes.DWORD),
                ]
            info = _INFO()
            if not get_info(handle, ctypes.byref(info)):
                raise OSError(ctypes.get_last_error(), "GetFileInformationByHandle failed")
            if info.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT:
                raise PermissionError("Katalog assets nie może zawierać punktów ponownej analizy.")
            if not info.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY:
                raise ValueError(f"{name.capitalize()} nie jest katalogiem.")
            resolved = final_path(handle)
            if expected_parent is not None:
                expected = ntpath.normcase(ntpath.normpath(ntpath.join(expected_parent, name)))
                if resolved != expected:
                    raise PermissionError("Ścieżka katalogu zmieniła się podczas bezpiecznego otwierania.")
            return handle, resolved
        except BaseException:
            close_handle(handle)
            raise

    def enumerate_directory(handle):
        buffer_size = 64 * 1024
        while buffer_size <= 4 * 1024 * 1024:
            buffer = ctypes.create_string_buffer(buffer_size)
            info_class = FILE_ID_BOTH_DIRECTORY_RESTART_INFO_CLASS
            collected = []
            restart_with_larger_buffer = False
            while True:
                ctypes.set_last_error(0)
                if not get_info_ex(handle, info_class, buffer, buffer_size):
                    error = ctypes.get_last_error()
                    if error in (ERROR_NO_MORE_FILES, ERROR_FILE_NOT_FOUND):
                        return collected
                    if error == ERROR_MORE_DATA:
                        restart_with_larger_buffer = True
                        break
                    raise OSError(error, "GetFileInformationByHandleEx directory enumeration failed")
                info_class = FILE_ID_BOTH_DIRECTORY_INFO_CLASS
                offset = 0
                while True:
                    name_offset = FILE_ID_BOTH_DIR_INFO.FileName.offset
                    if offset + name_offset > buffer_size:
                        raise ValueError("Nieprawidłowy bufor enumeracji katalogu Windows.")
                    entry = FILE_ID_BOTH_DIR_INFO.from_buffer(buffer, offset)
                    name_bytes = entry.FileNameLength
                    if (
                        name_bytes % 2 or name_bytes > 510
                        or name_bytes > buffer_size - offset - name_offset
                    ):
                        raise ValueError("Nieprawidłowa nazwa wpisu katalogu Windows.")
                    name = ctypes.wstring_at(
                        ctypes.addressof(buffer) + offset + name_offset, name_bytes // 2
                    )
                    collected.append((name, entry.FileAttributes))
                    if len(collected) > _MAX_ASSET_ENTRIES:
                        raise ValueError(f"Drzewo assets przekracza limit {_MAX_ASSET_ENTRIES} wpisów.")
                    next_offset = entry.NextEntryOffset
                    if not next_offset:
                        break
                    if next_offset < name_offset or offset + next_offset >= buffer_size:
                        raise ValueError("Nieprawidłowy offset wpisu katalogu Windows.")
                    offset += next_offset
            if restart_with_larger_buffer:
                if buffer_size == 4 * 1024 * 1024:
                    break
                buffer_size *= 2
                continue
        raise ValueError("Nie można zmieścić wpisów katalogu Windows w ograniczonym buforze.")

    workspace_root = product_root.parent.parent
    workspace_handle = products_handle = product_handle = assets_handle = None
    nested_handles = []
    try:
        resolved_workspace = workspace_root.resolve(strict=True)
        workspace_handle, workspace_final = open_directory(resolved_workspace, None, "workspace")
        products_handle, products_final = open_directory(
            workspace_root / "products", workspace_final, "products"
        )
        product_handle, product_final = open_directory(
            product_root, products_final, product_root.name
        )
        assets_handle, assets_final = open_directory(
            asset_root, product_final, "assets"
        )
        visited_entries = 0
        visited_directories = 1

        def walk(directory_path: Path, directory_handle, directory_final: str,
                 prefix: str, depth: int):
            nonlocal visited_entries, visited_directories
            if depth > _MAX_ASSET_DEPTH:
                raise ValueError(f"Katalog assets przekracza maksymalną głębokość {_MAX_ASSET_DEPTH}.")
            names = enumerate_directory(directory_handle)
            names.sort(key=lambda item: (item[0].casefold(), item[0]), reverse=True)
            for name, attributes in names:
                if name in {".", ".."}:
                    continue
                visited_entries += 1
                if visited_entries > _MAX_ASSET_ENTRIES:
                    raise ValueError(f"Drzewo assets przekracza limit {_MAX_ASSET_ENTRIES} wpisów.")
                if (
                    not name or len(name) > 255
                    or any(char in name for char in ("\\", "/", ":", "\x00"))
                    or name.endswith((" ", "."))
                    or name.split(".", 1)[0].casefold() in WINDOWS_RESERVED_NAMES
                    or any(ord(char) < 32 or ord(char) == 127 or 0xD800 <= ord(char) <= 0xDFFF for char in name)
                ):
                    raise ValueError("Nazwa zasobu nie jest prawidłową nazwą pliku Windows.")
                relative = f"{prefix}/{name}" if prefix else f"assets/{name}"
                if len(relative) > 240:
                    raise ValueError("Ścieżka zasobu przekracza limit 240 znaków.")
                if attributes & FILE_ATTRIBUTE_REPARSE_POINT:
                    raise PermissionError("Zasoby produktu nie mogą zawierać dowiązań symbolicznych ani punktów ponownej analizy.")
                if attributes & FILE_ATTRIBUTE_DEVICE:
                    raise ValueError("Katalog assets zawiera obiekt urządzenia.")
                candidate = directory_path / name
                if attributes & FILE_ATTRIBUTE_DIRECTORY:
                    next_depth = depth + 1
                    if next_depth > _MAX_ASSET_DEPTH:
                        raise ValueError(f"Katalog assets przekracza maksymalną głębokość {_MAX_ASSET_DEPTH}.")
                    visited_directories += 1
                    if visited_directories > _MAX_ASSET_DIRECTORIES:
                        raise ValueError(f"Katalog assets przekracza limit {_MAX_ASSET_DIRECTORIES} katalogów.")
                    child_handle, child_final = open_directory(candidate, directory_final, name)
                    nested_handles.append(child_handle)
                    try:
                        yield from walk(candidate, child_handle, child_final, relative, next_depth)
                    finally:
                        close_handle(child_handle)
                        nested_handles.remove(child_handle)
                else:
                    content = _read_bounded_regular_file_windows(
                        candidate, 2 * 1024 * 1024, "zasób produktu",
                        allowed_root=product_root, trusted_root=workspace_root,
                    )
                    yield relative, content

        yield from walk(asset_root, assets_handle, assets_final, "assets", 0)
        if (
            final_path(workspace_handle) != workspace_final
            or final_path(product_handle) != product_final
            or final_path(assets_handle) != assets_final
        ):
            raise ValueError("Workspace lub katalog produktu zmienił się podczas enumeracji.")
    finally:
        for handle in reversed(nested_handles):
            close_handle(handle)
        for handle in (assets_handle, product_handle, products_handle, workspace_handle):
            if handle not in (None, INVALID_HANDLE):
                close_handle(handle)


def _iter_bounded_asset_files(asset_root: Path, product_root: Path):
    """Yield bounded asset bytes; pin every traversed POSIX directory by file descriptor."""
    supports_relative = (
        os.name == "posix"
        and hasattr(os, "O_NOFOLLOW")
        and hasattr(os, "O_DIRECTORY")
        and os.open in os.supports_dir_fd
        and os.stat in os.supports_dir_fd
    )
    if os.name == "nt":
        yield from _iter_bounded_asset_files_windows(asset_root, product_root)
        return
    if not supports_relative:
        yield from _iter_bounded_asset_files_path(asset_root, product_root)
        return

    workspace_root = product_root.parent.parent
    try:
        workspace_fd = os.open(workspace_root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError as exc:
        raise ValueError("Nie można bezpiecznie otworzyć workspace produktu.") from exc
    products_fd = product_fd = assets_fd = None
    try:
        if not stat.S_ISDIR(os.fstat(workspace_fd).st_mode):
            raise ValueError("Workspace produktu nie jest katalogiem.")
        products_fd = _open_child_directory(workspace_fd, "products", "katalog produktów")
        product_fd = _open_child_directory(products_fd, product_root.name, "katalog produktu")
        assets_fd = _open_child_directory(product_fd, "assets", "katalog assets")
        visited_directories = 1
        visited_entries = 0

        def walk(directory_fd: int, depth: int, prefix: str):
            nonlocal visited_directories, visited_entries
            if depth > _MAX_ASSET_DEPTH:
                raise ValueError(f"Katalog assets przekracza maksymalną głębokość {_MAX_ASSET_DEPTH}.")
            try:
                with os.scandir(directory_fd) as iterator:
                    entries = []
                    for entry in iterator:
                        visited_entries += 1
                        if visited_entries > _MAX_ASSET_ENTRIES:
                            raise ValueError(f"Drzewo assets przekracza limit {_MAX_ASSET_ENTRIES} wpisów.")
                        entries.append(entry.name)
            except OSError as exc:
                raise ValueError("Nie można bezpiecznie odczytać katalogu assets.") from exc
            entries.sort(key=lambda name: (name.casefold(), name), reverse=True)
            for name in entries:
                try:
                    info = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
                except OSError as exc:
                    raise ValueError("Nie można sprawdzić zasobu produktu.") from exc
                relative = f"{prefix}/{name}" if prefix else f"assets/{name}"
                if len(relative) > 240:
                    raise ValueError("Ścieżka zasobu przekracza limit 240 znaków.")
                if stat.S_ISLNK(info.st_mode):
                    raise PermissionError("Zasoby produktu nie mogą zawierać dowiązań symbolicznych.")
                if stat.S_ISDIR(info.st_mode):
                    next_depth = depth + 1
                    if next_depth > _MAX_ASSET_DEPTH:
                        raise ValueError(f"Katalog assets przekracza maksymalną głębokość {_MAX_ASSET_DEPTH}.")
                    visited_directories += 1
                    if visited_directories > _MAX_ASSET_DIRECTORIES:
                        raise ValueError(f"Katalog assets przekracza limit {_MAX_ASSET_DIRECTORIES} katalogów.")
                    child_fd = _open_child_directory(directory_fd, name, "katalog zasobów")
                    try:
                        yield from walk(child_fd, next_depth, relative)
                    finally:
                        os.close(child_fd)
                elif stat.S_ISREG(info.st_mode):
                    content = _read_bounded_regular_file_at(directory_fd, name, 2 * 1024 * 1024, "zasób produktu", info)
                    yield relative, content
                else:
                    raise ValueError("Katalog assets zawiera obiekt niebędący zwykłym plikiem.")

        yield from walk(assets_fd, 0, "")
    finally:
        for descriptor in (assets_fd, product_fd, products_fd, workspace_fd):
            if descriptor is not None:
                os.close(descriptor)


def _validate_lead_reference(lead_id: str) -> None:
    if not isinstance(lead_id, str) or not lead_id or len(lead_id) > 64 or _has_forbidden_controls(lead_id):
        raise ValueError("Nieprawidłowy identyfikator leada.")


class BusinessPipeline:
    """Local product workflow and CRM tracker; never contacts leads or publishes work."""

    def __init__(self, path: str | Path = "data/astra.db", *, workspace: str | Path = "workspace") -> None:
        requested_path = Path(path).expanduser()
        if requested_path.is_symlink():
            raise ValueError("Ścieżka bazy pipeline nie może być dowiązaniem symbolicznym.")
        self.path = requested_path.resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.workspace = Path(workspace).expanduser().resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self._connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS products(
                id TEXT PRIMARY KEY,title TEXT NOT NULL,description TEXT NOT NULL,
                status TEXT NOT NULL,artifact_path TEXT,qa_notes TEXT,updated_at TEXT NOT NULL)""")
            product_columns = {row["name"] for row in db.execute("PRAGMA table_info(products)")}
            if "artifact_sha256" not in product_columns:
                db.execute("ALTER TABLE products ADD COLUMN artifact_sha256 TEXT")
            db.execute("""CREATE TABLE IF NOT EXISTS leads(
                id TEXT PRIMARY KEY,company TEXT NOT NULL,contact TEXT,need TEXT NOT NULL,
                status TEXT NOT NULL,estimated_value_minor INTEGER NOT NULL DEFAULT 0,
                notes TEXT NOT NULL DEFAULT '',updated_at TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'manual',source_url TEXT NOT NULL DEFAULT '')""")
            lead_columns = {row["name"] for row in db.execute("PRAGMA table_info(leads)")}
            if "source" not in lead_columns:
                db.execute("ALTER TABLE leads ADD COLUMN source TEXT NOT NULL DEFAULT 'manual'")
            if "source_url" not in lead_columns:
                db.execute("ALTER TABLE leads ADD COLUMN source_url TEXT NOT NULL DEFAULT ''")
            db.execute("CREATE INDEX IF NOT EXISTS idx_products_status ON products(status)")
            db.execute("""CREATE TABLE IF NOT EXISTS lead_events(
                id TEXT PRIMARY KEY,lead_id TEXT NOT NULL,event_type TEXT NOT NULL,
                summary TEXT NOT NULL,created_at TEXT NOT NULL,
                FOREIGN KEY(lead_id) REFERENCES leads(id) ON DELETE CASCADE)""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_lead_events_lead_time ON lead_events(lead_id, created_at)")
            db.execute("""CREATE TABLE IF NOT EXISTS lead_tasks(
                id TEXT PRIMARY KEY,lead_id TEXT NOT NULL,title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',due_at TEXT,status TEXT NOT NULL DEFAULT 'open',
                created_at TEXT NOT NULL,updated_at TEXT NOT NULL,
                FOREIGN KEY(lead_id) REFERENCES leads(id) ON DELETE CASCADE)""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_lead_tasks_lead_status_due ON lead_tasks(lead_id,status,due_at)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_leads_status ON leads(status)")

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA busy_timeout=10000")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def create_product(self, title: str, description: str) -> str:
        if not isinstance(title, str) or not isinstance(description, str):
            raise TypeError("Tytuł i opis produktu muszą być tekstem.")
        if not title.strip() or not description.strip():
            raise ValueError("Tytuł i opis produktu są wymagane.")
        if len(title) > 200 or len(description) > 10_000:
            raise ValueError("Dane produktu przekraczają dozwolony rozmiar.")
        identifier = str(uuid.uuid4())
        with self._lock, self._connection() as db:
            db.execute("INSERT INTO products (id,title,description,status,artifact_path,qa_notes,updated_at) VALUES (?,?,?,'idea',NULL,'',?)",
                       (identifier, title.strip(), description.strip(), datetime.now(timezone.utc).isoformat()))
        return identifier

    def list_products(self, status: str | None = None) -> list[dict[str, Any]]:
        with self._lock, self._connection() as db:
            rows = db.execute("SELECT * FROM products" + (" WHERE status=?" if status else "") + " ORDER BY updated_at DESC",
                              ((status,) if status else ())).fetchall()
        return [dict(row) for row in rows]

    def build_static_site(self, product_id: str, *, headline: str, body: str,
                          cta_label: str = "Contact", cta_url: str = "#contact",
                          style: str = "modern", services: list[str] | tuple[str, ...] | None = None) -> str:
        if not all(isinstance(value, str) and value.strip() for value in (headline, body, cta_label, cta_url)):
            raise ValueError("Treść strony i CTA nie mogą być puste.")
        if (
            cta_url != cta_url.strip()
            or any(ord(character) < 33 or character.isspace() for character in cta_url)
            or "\\" in cta_url
            or len(cta_url) > 2048
        ):
            raise ValueError("Adres CTA zawiera niedozwolone znaki lub jest zbyt długi.")
        try:
            parsed = urlparse(cta_url)
            port = parsed.port
            hostname = parsed.hostname.lower() if parsed.hostname else ""
            safe_anchor = parsed.scheme == "" and not parsed.netloc and cta_url.startswith("#")
            safe_https = False
            if (
                parsed.scheme.lower() == "https" and hostname
                and parsed.username is None and parsed.password is None
                and port in (None, 443)
                and not hostname.endswith("..") and "%" not in hostname
            ):
                normalized_hostname = hostname[:-1] if hostname.endswith(".") else hostname
                ascii_hostname = normalized_hostname.encode("idna").decode("ascii").lower()
                labels = ascii_hostname.split(".")
                try:
                    address = ipaddress.ip_address(ascii_hostname)
                except ValueError:
                    address = None
                local_name = (
                    ascii_hostname in {"localhost", "localhost.localdomain"}
                    or ascii_hostname.endswith((".localhost", ".localdomain", ".local", ".internal", ".lan", ".home.arpa"))
                )
                valid_dns_name = (
                    0 < len(ascii_hostname) <= 253
                    and len(labels) >= 2
                    and all(
                        0 < len(label) <= 63
                        and re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                        for label in labels
                    )
                    and re.fullmatch(r"[a-z][a-z0-9-]{0,61}[a-z0-9]|[a-z]{2,63}", labels[-1])
                )
                safe_https = (
                    (valid_dns_name and address is None and not local_name)
                    or (address is not None and address.is_global)
                )
        except ValueError as exc:
            raise ValueError("Nieprawidłowy adres CTA.") from exc
        if not (safe_https or safe_anchor):
            raise ValueError("CTA może wskazywać wyłącznie poprawny adres HTTPS lub kotwicę strony.")
        if len(headline) > 200 or len(body) > 10_000 or len(cta_label) > 80:
            raise ValueError("Treść strony przekracza dozwolony rozmiar.")
        themes = {
            "modern": ("#f4f6fb", "#ffffff", "#5145cd", "#172033"),
            "elegant": ("#f3eee7", "#fffaf3", "#8a6741", "#30261f"),
            "bold": ("#111827", "#1f2937", "#8a5a00", "#f9fafb"),
            "friendly": ("#effaf6", "#ffffff", "#0f6b58", "#15332d"),
        }
        if not isinstance(style, str) or style not in themes:
            raise ValueError("Nieznany styl strony.")
        if services is None:
            services = ()
        if not isinstance(services, (list, tuple)) or len(services) > 10:
            raise ValueError("Lista usług musi zawierać maksymalnie 10 pozycji.")
        if any(not isinstance(item, str) or not item.strip() or len(item) > 120 for item in services):
            raise ValueError("Każda usługa musi być tekstem o długości 1–120 znaków.")
        background, surface, accent, foreground = themes[style]
        with self._lock, self._connection() as db:
            row = db.execute("SELECT status FROM products WHERE id=?", (product_id,)).fetchone()
            if row is None:
                raise KeyError(product_id)
            if row["status"] != "building":
                raise ValueError("Produkt musi być w stanie building przed generowaniem.")
        relative = f"products/{product_id}/index.html"
        target = resolve_workspace_path(self.workspace, relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        service_cards = "".join(
            f'<article class="service-card"><h3>{html.escape(item)}</h3></article>'
            for item in services
        )
        services_section = (
            f'<section id="services" aria-labelledby="services-title"><h2 id="services-title">W czym pomagamy</h2>'
            f'<div class="service-grid">{service_cards}</div></section>'
            if services else ""
        )
        document = f"""<!doctype html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="{html.escape(body[:250], quote=True)}">
<meta name="theme-color" content="{background}">
<title>{html.escape(headline)}</title>
<style>
:root{{--page:{background};--surface:{surface};--accent:{accent};--text:{foreground};}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--page);color:var(--text);font:16px/1.65 system-ui,-apple-system,"Segoe UI",sans-serif}}
.site-header,main,footer{{width:min(1080px,calc(100% - 40px));margin-inline:auto}}
.site-header{{padding:28px 0;font-weight:700;letter-spacing:.04em}}
main{{padding:clamp(48px,10vw,112px) 0}}
.hero{{max-width:780px;padding:clamp(28px,6vw,64px);background:var(--surface);border-radius:24px;box-shadow:0 18px 60px rgba(0,0,0,.08)}}
h1{{font-size:clamp(2.4rem,7vw,5.2rem);line-height:1.04;letter-spacing:-.045em;margin:0 0 24px}}
h2{{font-size:clamp(1.7rem,4vw,2.5rem);line-height:1.15}}
p{{max-width:68ch}}
.cta{{display:inline-block;margin-top:22px;padding:13px 22px;border-radius:999px;background:var(--accent);color:#fff;text-decoration:none;font-weight:700}}
a:focus-visible{{outline:3px solid var(--text);outline-offset:4px}}
.service-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:16px}}
.service-card{{padding:22px;background:var(--surface);border-radius:16px}}
.service-card h3{{margin:0;font-size:1.1rem}}
footer{{padding:32px 0 48px;opacity:.8}}
@media(max-width:600px){{.site-header,main,footer{{width:min(100% - 28px,1080px)}}.hero{{border-radius:16px}}}}
@media(prefers-reduced-motion:reduce){{*{{scroll-behavior:auto!important;transition:none!important}}}}
</style>
</head>
<body>
<header class="site-header">{html.escape(headline)}</header>
<main>
<section class="hero" aria-labelledby="hero-title">
<h1 id="hero-title">{html.escape(headline)}</h1>
<p>{html.escape(body)}</p>
<a class="cta" href="{html.escape(cta_url, quote=True)}">{html.escape(cta_label)}</a>
</section>
{services_section}
</main>
<footer id="contact">Informacje i kontakt — zgodnie z ustaleniami projektu.</footer>
</body>
</html>"""
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", newline="\n", dir=target.parent,
                prefix=".index.", suffix=".tmp", delete=False,
            ) as stream:
                temporary_path = Path(stream.name)
                stream.write(document)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_path, target)
        except Exception:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            raise
        with self._lock, self._connection() as db:
            cursor = db.execute(
                "UPDATE products SET artifact_path=?,updated_at=? WHERE id=? AND status='building'",
                (relative, datetime.now(timezone.utc).isoformat(), product_id),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("Stan produktu zmienił się podczas generowania; artefakt nie został przypisany.")
        return relative

    def build_static_application(self, product_id: str, specification: Any) -> str:
        """Generate a deterministic, multi-view static application from a bounded manifest."""
        if not isinstance(product_id, str) or len(product_id) != 36:
            raise ValueError("Nieprawidłowy identyfikator produktu.")
        try:
            if str(uuid.UUID(product_id)) != product_id:
                raise ValueError("Identyfikator produktu musi być kanonicznym UUID.")
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Nieprawidłowy identyfikator produktu.") from exc
        with self._lock, self._connection() as db:
            row = db.execute("SELECT status FROM products WHERE id=?", (product_id,)).fetchone()
        if row is None:
            raise KeyError(product_id)
        if row["status"] != "building":
            raise ValueError("Produkt musi być w stanie building przed generowaniem.")
        html_bytes, manifest_bytes = render_static_application(specification)
        relative = f"products/{product_id}/index.html"
        target = resolve_workspace_path(self.workspace, relative)
        asset_dir = resolve_workspace_path(self.workspace, f"products/{product_id}/assets")
        manifest_target = resolve_workspace_path(self.workspace, f"products/{product_id}/assets/application-manifest.json")
        target.parent.mkdir(parents=True, exist_ok=True)
        if asset_dir.is_symlink() or (asset_dir.exists() and not asset_dir.is_dir()):
            raise PermissionError("Katalog assets nie może być dowiązaniem ani plikiem.")
        asset_dir.mkdir(parents=True, exist_ok=True)
        if asset_dir.is_symlink():
            raise PermissionError("Katalog assets nie może być dowiązaniem symbolicznym.")

        def atomic_write(path: Path, content: bytes, prefix: str) -> None:
            temporary_path: Path | None = None
            try:
                with tempfile.NamedTemporaryFile(dir=path.parent, prefix=prefix, suffix=".tmp", delete=False) as stream:
                    temporary_path = Path(stream.name)
                    stream.write(content)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary_path, path)
            except Exception:
                if temporary_path is not None:
                    temporary_path.unlink(missing_ok=True)
                raise

        atomic_write(target, html_bytes, ".application-index-")
        atomic_write(manifest_target, manifest_bytes, ".application-manifest-")
        with self._lock, self._connection() as db:
            cursor = db.execute(
                "UPDATE products SET artifact_path=?,updated_at=? WHERE id=? AND status='building'",
                (relative, datetime.now(timezone.utc).isoformat(), product_id),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("Stan produktu zmienił się podczas generowania; artefakt nie został przypisany.")
        return relative

    def advance_product(self, product_id: str, *, artifact_path: str | None = None,
                        qa_notes: str | None = None, approved_delivery: bool = False) -> str:
        if not isinstance(approved_delivery, bool):
            raise TypeError("approved_delivery musi być wartością bool.")
        if artifact_path is not None and not isinstance(artifact_path, str):
            raise TypeError("Ścieżka artefaktu musi być tekstem.")
        if qa_notes is not None and not isinstance(qa_notes, str):
            raise TypeError("Notatki QA muszą być tekstem.")
        with self._lock, self._connection() as db:
            row = db.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
            if row is None:
                raise KeyError(product_id)
            current = row["status"]
            if current == "ready" and not approved_delivery:
                raise PermissionError("Dostarczenie wymaga osobnej, jawnej zgody.")
            if approved_delivery and current != "ready":
                raise ValueError("Zgoda na dostarczenie może być użyta wyłącznie dla produktu ready.")
            if current not in _PRODUCT_STATES:
                raise ValueError("Produkt jest już dostarczony.")
            next_state = _PRODUCT_STATES[current]
            selected_path = artifact_path or row["artifact_path"]
            selected_notes = qa_notes if qa_notes is not None else row["qa_notes"]
            artifact_digest = row["artifact_sha256"]
            if next_state in {"qa", "ready"} and not selected_notes:
                raise ValueError("Przejście do QA/ready wymaga udokumentowanej kontroli jakości.")
            if next_state == "ready":
                if not selected_path:
                    raise ValueError("Produkt nie ma wskazanego artefaktu.")
                resolved = resolve_workspace_path(self.workspace, selected_path)
                if not resolved.is_file():
                    raise FileNotFoundError("Artefakt produktu nie istnieje w workspace.")
                source = _read_bounded_regular_file(resolved, 2 * 1024 * 1024, "artefakt produktu", allowed_root=(self.workspace if resolved.parent == self.workspace else self.workspace / "products" / product_id), trusted_root=self.workspace)
                from business.quality import inspect_static_html
                report = inspect_static_html(resolved)
                if not report["passed"]:
                    failures = "; ".join(report["failures"])
                    raise ValueError(f"Automatyczna kontrola jakości nie przeszła: {failures}")
                if _read_bounded_regular_file(resolved, 2 * 1024 * 1024, "artefakt produktu", allowed_root=(self.workspace if resolved.parent == self.workspace else self.workspace / "products" / product_id), trusted_root=self.workspace) != source:
                    raise RuntimeError("Artefakt zmienił się podczas kontroli jakości.")
                artifact_digest = hashlib.sha256(source).hexdigest()
                selected_notes = (selected_notes or "") + "\nAutomated QA: " + ", ".join(report["passed_checks"])
            elif next_state == "delivered":
                if not selected_path:
                    raise ValueError("Produkt nie ma wskazanego artefaktu.")
                resolved = resolve_workspace_path(self.workspace, selected_path)
                if not resolved.is_file():
                    raise FileNotFoundError("Artefakt produktu nie istnieje w workspace.")
                source = _read_bounded_regular_file(resolved, 2 * 1024 * 1024, "artefakt produktu", allowed_root=(self.workspace if resolved.parent == self.workspace else self.workspace / "products" / product_id), trusted_root=self.workspace)
                from business.quality import inspect_static_html
                report = inspect_static_html(resolved)
                if not report["passed"]:
                    raise ValueError("Produkt nie przechodzi ponownej kontroli przed dostarczeniem.")
                if _read_bounded_regular_file(resolved, 2 * 1024 * 1024, "artefakt produktu", allowed_root=(self.workspace if resolved.parent == self.workspace else self.workspace / "products" / product_id), trusted_root=self.workspace) != source:
                    raise RuntimeError("Artefakt zmienił się podczas kontroli przed dostarczeniem.")
                current_digest = hashlib.sha256(source).hexdigest()
                if artifact_digest and current_digest != artifact_digest:
                    raise ValueError("Artefakt zmienił się po zatwierdzeniu QA; nie można go dostarczyć.")
                artifact_digest = current_digest
            db.execute(
                "UPDATE products SET status=?,artifact_path=?,qa_notes=?,artifact_sha256=?,updated_at=? WHERE id=?",
                (next_state, selected_path, selected_notes, artifact_digest,
                 datetime.now(timezone.utc).isoformat(), product_id),
            )
            return next_state

    def create_delivery_package(self, product_id: str) -> str:
        """Create a bounded, reproducible handover ZIP for a QA-approved product."""
        if not isinstance(product_id, str) or len(product_id) != 36:
            raise ValueError("Nieprawidłowy identyfikator produktu.")
        try:
            if str(uuid.UUID(product_id)) != product_id:
                raise ValueError("Identyfikator produktu musi być kanonicznym UUID.")
        except (ValueError, AttributeError) as exc:
            raise ValueError("Nieprawidłowy identyfikator produktu.") from exc
        with self._lock, self._connection() as db:
            row = db.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        if row is None:
            raise KeyError(product_id)
        if row["status"] not in {"ready", "delivered"}:
            raise PermissionError("Paczka może powstać wyłącznie dla produktu po zatwierdzeniu QA.")
        relative = row["artifact_path"]
        if not relative:
            raise ValueError("Produkt nie ma artefaktu do spakowania.")
        artifact = resolve_workspace_path(self.workspace, relative)
        source = _read_bounded_regular_file(artifact, 2 * 1024 * 1024, "artefakt produktu", allowed_root=(self.workspace if artifact.parent == self.workspace else self.workspace / "products" / product_id), trusted_root=self.workspace)
        digest = hashlib.sha256(source).hexdigest()
        if not row["artifact_sha256"] or digest != row["artifact_sha256"]:
            raise ValueError("Artefakt zmienił się po QA; paczka nie zostanie utworzona.")
        from business.quality import inspect_static_html
        report = inspect_static_html(artifact)
        if not report["passed"]:
            raise ValueError("Artefakt nie przechodzi ponownej kontroli QA.")
        if hashlib.sha256(_read_bounded_regular_file(artifact, 2 * 1024 * 1024, "artefakt produktu", allowed_root=(self.workspace if artifact.parent == self.workspace else self.workspace / "products" / product_id), trusted_root=self.workspace)).hexdigest() != digest:
            raise RuntimeError("Artefakt zmienił się podczas przygotowywania paczki.")
        manifest = {
            "schema_version": 1,
            "product_id": product_id,
            "title": row["title"],
            "description": row["description"],
            "artifact": "index.html",
            "artifact_sha256": digest,
            "artifact_bytes": len(source),
            "qa_passed": True,
            "qa_checks": report["passed_checks"],
        }
        handover = (
            f"# {row['title']}\n\n"
            f"{row['description']}\n\n"
            "## Zawartość paczki\n\n"
            "- `index.html` — gotowa statyczna strona.\n"
            "- `manifest.json` — metadane produktu i suma SHA-256 artefaktu.\n\n"
            "## Kontrola jakości\n\n"
            "Automatyczna kontrola statycznego HTML zakończona pomyślnie. "
            "Przed publikacją sprawdź stronę w docelowej przeglądarce i środowisku hostingu.\n\n"
            "## Publikacja\n\n"
            "Ta paczka nie została opublikowana ani wdrożona. Skonfiguruj hosting, "
            "domenę, formularze i analitykę zgodnie z uzgodnionym zakresem klienta.\n"
        )
        package_relative = f"products/{product_id}/delivery-package.zip"
        package = resolve_workspace_path(self.workspace, package_relative)
        package.parent.mkdir(parents=True, exist_ok=True)
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(dir=package.parent, prefix=".delivery-", suffix=".tmp", delete=False) as stream:
                temporary = Path(stream.name)
            with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
                archive.writestr("index.html", source)
                archive.writestr("HANDOVER.md", handover)
                archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
            if temporary.stat().st_size > 4 * 1024 * 1024:
                raise ValueError("Wygenerowana paczka przekracza limit 4 MiB.")
            with temporary.open("r+b") as stream:
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, package)
        except Exception:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            raise
        return package_relative
    def verify_delivery_package(self, product_id: str) -> dict[str, Any]:
        """Verify the exact bounded handover archive against the QA-approved artifact."""
        if not isinstance(product_id, str) or len(product_id) != 36:
            raise ValueError("Nieprawidłowy identyfikator produktu.")
        try:
            if str(uuid.UUID(product_id)) != product_id:
                raise ValueError("Identyfikator produktu musi być kanonicznym UUID.")
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Nieprawidłowy identyfikator produktu.") from exc
        with self._lock, self._connection() as db:
            row = db.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        if row is None:
            raise KeyError(product_id)
        if row["status"] not in {"ready", "delivered"}:
            raise PermissionError("Weryfikacja paczki wymaga produktu po zatwierdzeniu QA.")
        if not row["artifact_path"] or not row["artifact_sha256"]:
            raise ValueError("Produkt nie ma zatwierdzonego artefaktu i sumy kontrolnej.")
        artifact = resolve_workspace_path(self.workspace, row["artifact_path"])
        package_relative = f"products/{product_id}/delivery-package.zip"
        package = resolve_workspace_path(self.workspace, package_relative)
        source = _read_bounded_regular_file(artifact, 2 * 1024 * 1024, "artefakt", allowed_root=(self.workspace if artifact.parent == self.workspace else self.workspace / "products" / product_id), trusted_root=self.workspace)
        package_bytes = _read_bounded_regular_file(package, 4 * 1024 * 1024, "paczka", allowed_root=self.workspace / "products" / product_id, trusted_root=self.workspace)
        artifact_size = len(source)
        digest = hashlib.sha256(source).hexdigest()
        if digest != row["artifact_sha256"]:
            raise ValueError("Artefakt źródłowy zmienił się po zatwierdzeniu QA.")
        from business.quality import inspect_static_html
        report = inspect_static_html(artifact)
        if not report["passed"]:
            raise ValueError("Artefakt źródłowy nie przechodzi ponownej kontroli QA.")
        try:
            with zipfile.ZipFile(io.BytesIO(package_bytes), "r") as archive:
                infos = archive.infolist()
                names = [item.filename for item in infos]
                expected = {"index.html", "HANDOVER.md", "manifest.json"}
                if len(names) != 3 or set(names) != expected or len(set(names)) != len(names):
                    raise ValueError("Paczka musi zawierać dokładnie trzy oczekiwane pliki.")
                for item in infos:
                    if item.is_dir() or item.flag_bits & 0x1 or item.file_size > 2 * 1024 * 1024:
                        raise ValueError("Paczka zawiera katalog, plik szyfrowany lub nadmiernie duży wpis.")
                    if item.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}:
                        raise ValueError("Paczka używa nieobsługiwanej metody kompresji.")
                    unix_mode = (item.external_attr >> 16) & 0xFFFF
                    unix_type = stat.S_IFMT(unix_mode)
                    if item.create_system == 3 and unix_type not in {0, stat.S_IFREG}:
                        raise ValueError("Paczka zawiera dowiązanie symboliczne lub plik specjalny.")
                    if item.compress_size > 4 * 1024 * 1024:
                        raise ValueError("Wpis paczki przekracza limit rozmiaru.")
                if sum(item.file_size for item in infos) > 2 * 1024 * 1024 + 16 * 1024:
                    raise ValueError("Łączny rozmiar rozpakowanej paczki przekracza limit.")
                packaged_html = archive.read("index.html")
                manifest_raw = archive.read("manifest.json")
                handover = archive.read("HANDOVER.md")
                if len(packaged_html) != len(source) or hashlib.sha256(packaged_html).hexdigest() != digest:
                    raise ValueError("HTML w paczce nie odpowiada artefaktowi zatwierdzonemu przez QA.")
                manifest = json.loads(manifest_raw.decode("utf-8"))
                if not isinstance(manifest, dict):
                    raise ValueError("Manifest paczki ma nieprawidłowy format.")
                expected_manifest = {
                    "schema_version": 1, "product_id": product_id, "title": row["title"],
                    "description": row["description"], "artifact": "index.html",
                    "artifact_sha256": digest, "artifact_bytes": len(source), "qa_passed": True,
                    "qa_checks": report["passed_checks"],
                }
                if manifest != expected_manifest:
                    raise ValueError("Manifest paczki nie odpowiada bieżącemu artefaktowi i wynikowi QA.")
                if not handover.startswith(f"# {row['title']}\n".encode("utf-8")):
                    raise ValueError("Dokument przekazania nie odpowiada produktowi.")
                if archive.testzip() is not None:
                    raise ValueError("Paczka zawiera uszkodzony wpis ZIP.")
        except (OSError, zipfile.BadZipFile, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Nie można bezpiecznie odczytać paczki ZIP.") from exc
        return {
            "passed": True, "product_id": product_id, "package_path": package_relative,
            "artifact_sha256": digest, "artifact_bytes": len(source),
            "entries": ["index.html", "HANDOVER.md", "manifest.json"],
            "qa_checks": report["passed_checks"],
        }

    def create_delivery_package_v2(self, product_id: str, files: dict[str, bytes] | None = None) -> str:
        """Create a multi-file v2 handover ZIP for a QA-approved product."""
        if not isinstance(product_id, str) or len(product_id) != 36:
            raise ValueError("Nieprawidłowy identyfikator produktu.")
        try:
            if str(uuid.UUID(product_id)) != product_id:
                raise ValueError("Identyfikator produktu musi być kanonicznym UUID.")
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Nieprawidłowy identyfikator produktu.") from exc
        with self._lock, self._connection() as db:
            row = db.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        if row is None:
            raise KeyError(product_id)
        if row["status"] not in {"ready", "delivered"}:
            raise PermissionError("Paczka może powstać wyłącznie dla produktu po zatwierdzeniu QA.")
        if not row["artifact_path"] or not row["artifact_sha256"]:
            raise ValueError("Produkt nie ma zatwierdzonego artefaktu i sumy kontrolnej.")
        artifact = resolve_workspace_path(self.workspace, row["artifact_path"])
        source = _read_bounded_regular_file(artifact, 2 * 1024 * 1024, "artefakt produktu", allowed_root=(self.workspace if artifact.parent == self.workspace else self.workspace / "products" / product_id), trusted_root=self.workspace)
        digest = hashlib.sha256(source).hexdigest()
        if digest != row["artifact_sha256"]:
            raise ValueError("Artefakt zmienił się po QA; paczka nie zostanie utworzona.")
        from business.quality import inspect_static_html
        report = inspect_static_html(artifact)
        if not report["passed"]:
            raise ValueError("Artefakt nie przechodzi ponownej kontroli QA.")
        if hashlib.sha256(_read_bounded_regular_file(artifact, 2 * 1024 * 1024, "artefakt produktu", allowed_root=(self.workspace if artifact.parent == self.workspace else self.workspace / "products" / product_id), trusted_root=self.workspace)).hexdigest() != digest:
            raise RuntimeError("Artefakt zmienił się podczas przygotowywania paczki.")
        if files is None:
            files = {"index.html": source}
            products_root = self.workspace / "products"
            product_root = products_root / product_id
            asset_root = product_root / "assets"
            for directory in (products_root, product_root, asset_root):
                if directory.is_symlink():
                    raise PermissionError("Katalog produktu lub assets nie może być dowiązaniem symbolicznym.")
                if directory.exists() and not directory.is_dir():
                    raise ValueError("Ścieżka katalogu produktu/assets nie jest katalogiem.")
            if asset_root.exists():
                total_asset_bytes = 0
                seen_asset_paths: set[str] = set()
                for relative_asset, asset_bytes in _iter_bounded_asset_files(asset_root, product_root):
                    if len(files) >= 128:
                        raise ValueError("Katalog assets przekracza limit 128 plików.")
                    folded_asset_path = relative_asset.casefold()
                    if folded_asset_path in seen_asset_paths:
                        raise ValueError("Zasoby paczki zawierają ścieżki różniące się wyłącznie wielkością liter.")
                    seen_asset_paths.add(folded_asset_path)
                    total_asset_bytes += len(asset_bytes)
                    if total_asset_bytes > 8 * 1024 * 1024 - len(source):
                        raise ValueError("Łączny rozmiar zasobów przekracza limit 8 MiB.")
                    files[relative_asset] = asset_bytes
        if not isinstance(files, dict) or files.get("index.html") != source:
            raise ValueError("Paczka v2 musi zawierać index.html identyczny z artefaktem zatwierdzonym przez QA.")
        from business.delivery_zip import build_delivery_zip
        archive_bytes = build_delivery_zip(files)
        package_relative = f"products/{product_id}/delivery-package-v2.zip"
        package = resolve_workspace_path(self.workspace, package_relative)
        package.parent.mkdir(parents=True, exist_ok=True)
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(dir=package.parent, prefix=".delivery-v2-", suffix=".tmp", delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(archive_bytes)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, package)
        except Exception:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            raise
        return package_relative

    def verify_delivery_package_v2(self, product_id: str) -> dict[str, Any]:
        """Verify a v2 package and bind its index.html to the QA-approved artifact."""
        if not isinstance(product_id, str) or len(product_id) != 36:
            raise ValueError("Nieprawidłowy identyfikator produktu.")
        try:
            if str(uuid.UUID(product_id)) != product_id:
                raise ValueError("Identyfikator produktu musi być kanonicznym UUID.")
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Nieprawidłowy identyfikator produktu.") from exc
        with self._lock, self._connection() as db:
            row = db.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        if row is None:
            raise KeyError(product_id)
        if row["status"] not in {"ready", "delivered"}:
            raise PermissionError("Weryfikacja paczki wymaga produktu po zatwierdzeniu QA.")
        if not row["artifact_path"] or not row["artifact_sha256"]:
            raise ValueError("Produkt nie ma zatwierdzonego artefaktu i sumy kontrolnej.")
        artifact = resolve_workspace_path(self.workspace, row["artifact_path"])
        source = _read_bounded_regular_file(artifact, 2 * 1024 * 1024, "artefakt", allowed_root=(self.workspace if artifact.parent == self.workspace else self.workspace / "products" / product_id), trusted_root=self.workspace)
        digest = hashlib.sha256(source).hexdigest()
        if digest != row["artifact_sha256"]:
            raise ValueError("Artefakt źródłowy zmienił się po zatwierdzeniu QA.")
        from business.quality import inspect_static_html
        report = inspect_static_html(artifact)
        if not report["passed"]:
            raise ValueError("Artefakt źródłowy nie przechodzi ponownej kontroli QA.")
        package_relative = f"products/{product_id}/delivery-package-v2.zip"
        package = resolve_workspace_path(self.workspace, package_relative)
        if not package.exists():
            raise ValueError("Paczka v2 nie istnieje.")
        package_bytes = _read_bounded_regular_file(package, 10 * 1024 * 1024, "paczka v2", allowed_root=self.workspace / "products" / product_id, trusted_root=self.workspace)
        from business.delivery_zip import verify_delivery_zip
        result = verify_delivery_zip(package_bytes)
        try:
            with zipfile.ZipFile(io.BytesIO(package_bytes), "r") as archive:
                if "index.html" not in archive.namelist() or archive.read("index.html") != source:
                    raise ValueError("index.html w paczce v2 nie odpowiada artefaktowi zatwierdzonemu przez QA.")
        except (OSError, zipfile.BadZipFile, KeyError) as exc:
            raise ValueError("Nie można bezpiecznie odczytać paczki ZIP v2.") from exc
        return {
            **result, "product_id": product_id, "package_path": package_relative,
            "artifact_sha256": digest, "artifact_bytes": len(source),
            "qa_checks": report["passed_checks"],
        }


    def list_product_assets(self, product_id: str) -> list[dict[str, Any]]:
        """List bounded metadata for a product's local assets without executing them."""
        if not isinstance(product_id, str) or len(product_id) != 36:
            raise ValueError("Nieprawidłowy identyfikator produktu.")
        try:
            if str(uuid.UUID(product_id)) != product_id:
                raise ValueError("Identyfikator produktu musi być kanonicznym UUID.")
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Nieprawidłowy identyfikator produktu.") from exc
        with self._lock, self._connection() as db:
            row = db.execute("SELECT id FROM products WHERE id=?", (product_id,)).fetchone()
        if row is None:
            raise KeyError(product_id)

        products_root = self.workspace / "products"
        product_root = products_root / product_id
        asset_root = product_root / "assets"
        for directory in (products_root, product_root, asset_root):
            if directory.is_symlink():
                raise PermissionError("Katalog produktu lub assets nie może być dowiązaniem symbolicznym.")
            if directory.exists() and not directory.is_dir():
                raise ValueError("Ścieżka katalogu produktu/assets nie jest katalogiem.")
        if not asset_root.exists():
            return []

        assets: list[dict[str, Any]] = []
        seen_asset_paths: set[str] = set()
        total_bytes = 0
        for relative_asset, content in _iter_bounded_asset_files(asset_root, product_root):
            folded_asset_path = relative_asset.casefold()
            if folded_asset_path in seen_asset_paths:
                raise ValueError("Zasoby produktu zawierają ścieżki różniące się wyłącznie wielkością liter.")
            seen_asset_paths.add(folded_asset_path)
            if len(assets) >= 128:
                raise ValueError("Katalog assets przekracza limit 128 plików.")
            total_bytes += len(content)
            if total_bytes > 8 * 1024 * 1024:
                raise ValueError("Łączny rozmiar zasobów przekracza limit 8 MiB.")
            assets.append({
                "path": relative_asset,
                "bytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
            })
        return sorted(assets, key=lambda item: item["path"].casefold())

    def add_lead(self, company: str, need: str, contact: str | None = None,
                 estimated_value_minor: int = 0, *, source: str = "manual",
                 source_url: str = "") -> str:
        if not isinstance(company, str) or not isinstance(need, str):
            raise TypeError("Firma i potrzeba leada muszą być tekstem.")
        if contact is not None and not isinstance(contact, str):
            raise TypeError("Kontakt leada musi być tekstem lub None.")
        if not company.strip() or not need.strip():
            raise ValueError("Firma i potrzeba leada są wymagane.")
        if _has_forbidden_controls(company) or _has_forbidden_controls(need) or (
            contact is not None and _has_forbidden_controls(contact)
        ):
            raise ValueError("Dane leada nie mogą zawierać znaków sterujących.")
        if len(company) > 200 or len(need) > 10_000 or (contact is not None and len(contact) > 500):
            raise ValueError("Dane leada przekraczają dozwolony rozmiar.")
        if (not isinstance(source, str) or not source.strip() or len(source) > 80
                or _has_forbidden_controls(source)):
            raise ValueError("Źródło leada musi mieć 1–80 znaków bez znaków sterujących.")
        if not isinstance(source_url, str) or len(source_url) > 2048:
            raise ValueError("Adres źródła jest nieprawidłowy.")
        if source_url:
            try:
                parsed_source = urlparse(source_url)
                _ = parsed_source.port
                valid_source = (
                    parsed_source.scheme == "https" and bool(parsed_source.hostname)
                    and parsed_source.username is None and parsed_source.password is None
                    and not any(char.isspace() for char in source_url)
                    and not _has_forbidden_controls(source_url)
                )
            except ValueError:
                valid_source = False
            if not valid_source:
                raise ValueError("Adres źródła musi być poprawnym adresem HTTPS.")
        if isinstance(estimated_value_minor, bool) or not isinstance(estimated_value_minor, int):
            raise TypeError("Szacowana wartość musi być liczbą całkowitą w najmniejszych jednostkach waluty.")
        if not 0 <= estimated_value_minor <= 10**12:
            raise ValueError("Szacowana wartość musi mieścić się w zakresie 0–10^12.")
        identifier = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connection() as db:
            db.execute(
                """INSERT INTO leads
                   (id,company,contact,need,status,estimated_value_minor,notes,updated_at,source,source_url)
                   VALUES (?,?,?,?,'new',?,'',?,?,?)""",
                (identifier, company.strip(), contact, need.strip(), estimated_value_minor,
                 now, source.strip(), source_url.strip()),
            )
            db.execute(
                "INSERT INTO lead_events(id,lead_id,event_type,summary,created_at) VALUES (?,?,?,?,?)",
                (str(uuid.uuid4()), identifier, "lead.created", f"Lead dodany ze źródła: {source.strip()}", now),
            )
        return identifier


    def import_leads_csv(self, file_path: str | Path) -> dict[str, Any]:
        """Import a user-selected CSV of manually reviewed public business prospects.

        Required columns: company, need. Optional: contact, source, source_url.
        This only creates local CRM records; it never fetches URLs or contacts anyone.
        """
        path = Path(file_path).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError("Nie znaleziono pliku CSV.")
        if path.stat().st_size <= 0 or path.stat().st_size > 5 * 1024 * 1024:
            raise ValueError("Plik CSV musi mieć rozmiar od 1 bajta do 5 MiB.")

        try:
            with path.open("r", encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream)
                if not reader.fieldnames:
                    raise ValueError("CSV musi zawierać nagłówek.")
                original_headers = reader.fieldnames
                normalized_headers = [header.strip().casefold() if header else "" for header in original_headers]
                if any(not header for header in normalized_headers) or len(set(normalized_headers)) != len(normalized_headers):
                    raise ValueError("Nagłówki CSV muszą być niepuste i unikalne.")
                if not {"company", "need"} <= set(normalized_headers):
                    raise ValueError("CSV musi zawierać kolumny company i need.")
                rows = []
                for row_number, raw in enumerate(reader, start=2):
                    if row_number > 501:
                        raise ValueError("CSV przekracza limit 500 rekordów.")
                    if None in raw:
                        rows.append((row_number, None))
                        continue
                    rows.append((row_number, {
                        normalized_headers[index]: (raw.get(original_headers[index]) or "").strip()
                        for index in range(len(original_headers))
                    }))
        except UnicodeDecodeError as exc:
            raise ValueError("CSV musi być zapisany w UTF-8 lub UTF-8 BOM.") from exc
        except csv.Error as exc:
            raise ValueError("Nieprawidłowa struktura pliku CSV.") from exc

        existing_by_company: dict[str, set[str]] = {}
        for lead in self.list_leads():
            company_key = " ".join(lead["company"].casefold().split())
            existing_by_company.setdefault(company_key, set()).add((lead.get("source_url") or "").strip().casefold())

        seen_in_file: set[tuple[str, str]] = set()
        created = duplicates = rejected = 0
        errors: list[str] = []
        for row_number, row in rows:
            if row is None:
                rejected += 1
                if len(errors) < 20:
                    errors.append(f"Wiersz {row_number}: za dużo pól.")
                continue
            company = row.get("company") or ""
            need = row.get("need") or ""
            contact = row.get("contact", "") or None
            source = row.get("source", "") or "csv_import"
            source_url = row.get("source_url") or ""
            company_key = " ".join(company.casefold().split())
            url_key = source_url.casefold()
            if not company_key or not need:
                rejected += 1
                if len(errors) < 20:
                    errors.append(f"Wiersz {row_number}: wymagane są company i need.")
                continue
            existing_urls = existing_by_company.get(company_key, set())
            if (company_key, url_key) in seen_in_file or (
                company_key in existing_by_company
                and (not url_key or "" in existing_urls or url_key in existing_urls)
            ):
                duplicates += 1
                continue
            try:
                self.add_lead(company, need, contact, source=source, source_url=source_url)
            except (TypeError, ValueError) as exc:
                rejected += 1
                if len(errors) < 20:
                    errors.append(f"Wiersz {row_number}: {exc}")
                continue
            created += 1
            seen_in_file.add((company_key, url_key))
            existing_by_company.setdefault(company_key, set()).add(url_key)

        return {"created": created, "duplicates": duplicates, "rejected": rejected, "errors": errors}

    def update_lead(self, lead_id: str, status: str, notes: str = "") -> None:
        _validate_lead_reference(lead_id)
        if not isinstance(status, str) or status not in _LEAD_STATES:
            raise ValueError("Nieznany status leada.")
        if not isinstance(notes, str):
            raise TypeError("Notatki leada muszą być tekstem.")
        if len(notes) > 4000 or any((ord(char) < 32 and char not in "\n\r\t") or ord(char) == 127 for char in notes):
            raise ValueError("Notatki mogą mieć maksymalnie 4000 znaków bez niedozwolonych znaków sterujących.")
        normalized_notes = notes
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connection() as db:
            previous = db.execute("SELECT status,notes FROM leads WHERE id=?", (lead_id,)).fetchone()
            if previous is None:
                raise KeyError(lead_id)
            changes = []
            if previous["status"] != status:
                changes.append(f"Status: {previous['status']} → {status}")
            if previous["notes"] != normalized_notes:
                changes.append("Zmieniono notatki leada.")
            if not changes:
                return
            db.execute("UPDATE leads SET status=?,notes=?,updated_at=? WHERE id=?",
                       (status, normalized_notes, now, lead_id))
            db.execute(
                "INSERT INTO lead_events(id,lead_id,event_type,summary,created_at) VALUES (?,?,?,?,?)",
                (str(uuid.uuid4()), lead_id, "lead.updated", "; ".join(changes), now),
            )

    def record_lead_event(self, lead_id: str, event_type: str, summary: str) -> str:
        _validate_lead_reference(lead_id)
        if not isinstance(event_type, str) or not event_type or len(event_type) > 80:
            raise ValueError("Typ zdarzenia CRM musi mieć 1–80 znaków.")
        if not event_type[0].isalpha() or any(not (char.isalnum() or char in "._-") for char in event_type):
            raise ValueError("Typ zdarzenia CRM zawiera niedozwolone znaki.")
        if (not isinstance(summary, str) or not summary.strip() or len(summary) > 2000
                or any((ord(char) < 32 and char not in "\n\r\t") or ord(char) == 127 for char in summary)):
            raise ValueError("Opis zdarzenia CRM musi mieć 1–2000 znaków bez niedozwolonych znaków sterujących.")
        identifier = str(uuid.uuid4())
        with self._lock, self._connection() as db:
            if db.execute("SELECT 1 FROM leads WHERE id=?", (lead_id,)).fetchone() is None:
                raise KeyError(lead_id)
            db.execute(
                "INSERT INTO lead_events(id,lead_id,event_type,summary,created_at) VALUES (?,?,?,?,?)",
                (identifier, lead_id, event_type, summary.strip(), datetime.now(timezone.utc).isoformat()),
            )
        return identifier

    def list_lead_events(self, lead_id: str, limit: int = 100) -> list[dict[str, Any]]:
        _validate_lead_reference(lead_id)
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("Limit historii CRM musi mieścić się w zakresie 1–500.")
        with self._lock, self._connection() as db:
            if db.execute("SELECT 1 FROM leads WHERE id=?", (lead_id,)).fetchone() is None:
                raise KeyError(lead_id)
            rows = db.execute(
                "SELECT id,event_type,summary,created_at FROM lead_events WHERE lead_id=? ORDER BY created_at DESC,id DESC LIMIT ?",
                (lead_id, limit),
            ).fetchall()
        return [dict(row) for row in reversed(rows)]

    @staticmethod
    def _normalize_due_at(due_at: str | None) -> str | None:
        if due_at is None or due_at == "":
            return None
        if not isinstance(due_at, str) or len(due_at) > 64:
            raise ValueError("Termin zadania musi być tekstem ISO 8601 z przesunięciem strefy.")
        try:
            parsed = datetime.fromisoformat(due_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("Termin zadania musi być poprawną datą ISO 8601.") from exc
        if parsed.tzinfo is None:
            raise ValueError("Termin zadania musi zawierać strefę czasową, np. +01:00 lub Z.")
        return parsed.astimezone(timezone.utc).isoformat()

    def add_lead_task(
        self, lead_id: str, title: str, description: str = "", due_at: str | None = None
    ) -> str:
        if not isinstance(title, str) or not title.strip() or len(title) > 200 or any(ord(char) < 32 for char in title):
            raise ValueError("Tytuł zadania musi mieć 1–200 znaków i nie może zawierać znaków sterujących.")
        if not isinstance(description, str) or len(description) > 2000 or any(ord(char) < 32 and char not in "\n\r\t" for char in description):
            raise ValueError("Opis zadania może mieć maksymalnie 2000 znaków i nie może zawierać niedozwolonych znaków.")
        try:
            if str(uuid.UUID(lead_id)) != lead_id:
                raise ValueError("Nieprawidłowy identyfikator leada.")
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Nieprawidłowy identyfikator leada.") from exc
        normalized_due = self._normalize_due_at(due_at)
        identifier = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connection() as db:
            if db.execute("SELECT 1 FROM leads WHERE id=?", (lead_id,)).fetchone() is None:
                raise KeyError(lead_id)
            db.execute(
                "INSERT INTO lead_tasks(id,lead_id,title,description,due_at,status,created_at,updated_at) VALUES (?,?,?,?,?,'open',?,?)",
                (identifier, lead_id, title.strip(), description.strip(), normalized_due, now, now),
            )
            summary = f"Dodano zadanie CRM: {title.strip()}"
            if normalized_due:
                summary += f" (termin UTC: {normalized_due})"
            db.execute(
                "INSERT INTO lead_events(id,lead_id,event_type,summary,created_at) VALUES (?,?,?,?,?)",
                (str(uuid.uuid4()), lead_id, "task.created", summary, now),
            )
        return identifier

    def update_lead_task(self, task_id: str, status: str) -> None:
        try:
            if str(uuid.UUID(task_id)) != task_id:
                raise ValueError("Nieprawidłowy identyfikator zadania.")
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Nieprawidłowy identyfikator zadania.") from exc
        if not isinstance(status, str) or status not in {"open", "done", "cancelled"}:
            raise ValueError("Status zadania musi być open, done lub cancelled.")
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connection() as db:
            task = db.execute(
                "SELECT lead_id,title,status FROM lead_tasks WHERE id=?", (task_id,)
            ).fetchone()
            if task is None:
                raise KeyError(task_id)
            if task["status"] == status:
                return
            db.execute(
                "UPDATE lead_tasks SET status=?,updated_at=? WHERE id=?",
                (status, now, task_id),
            )
            db.execute(
                "INSERT INTO lead_events(id,lead_id,event_type,summary,created_at) VALUES (?,?,?,?,?)",
                (str(uuid.uuid4()), task["lead_id"], "task.updated",
                 f"Zadanie CRM „{task['title']}”: {task['status']} → {status}", now),
            )

    def list_lead_tasks(
        self, lead_id: str, *, status: str | None = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        try:
            if str(uuid.UUID(lead_id)) != lead_id:
                raise ValueError("Nieprawidłowy identyfikator leada.")
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Nieprawidłowy identyfikator leada.") from exc
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("Limit zadań CRM musi mieścić się w zakresie 1–500.")
        if status is not None and (not isinstance(status, str) or status not in {"open", "done", "cancelled"}):
            raise ValueError("Nieznany status zadania CRM.")
        with self._lock, self._connection() as db:
            if db.execute("SELECT 1 FROM leads WHERE id=?", (lead_id,)).fetchone() is None:
                raise KeyError(lead_id)
            query = "SELECT * FROM lead_tasks WHERE lead_id=?"
            params: list[Any] = [lead_id]
            if status is not None:
                query += " AND status=?"
                params.append(status)
            query += " ORDER BY CASE WHEN due_at IS NULL THEN 1 ELSE 0 END,due_at,created_at LIMIT ?"
            params.append(limit)
            rows = db.execute(query, tuple(params)).fetchall()
        return [dict(row) for row in rows]

    def list_leads(self, status: str | None = None) -> list[dict[str, Any]]:
        with self._lock, self._connection() as db:
            rows = db.execute("SELECT * FROM leads" + (" WHERE status=?" if status else "") + " ORDER BY updated_at DESC",
                              ((status,) if status else ())).fetchall()
        return [dict(row) for row in rows]
