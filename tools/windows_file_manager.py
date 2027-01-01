from __future__ import annotations

"""Handle-anchored Windows workspace I/O."""

import ctypes
import ntpath
import os
from pathlib import Path
from ctypes import wintypes


class _Info(ctypes.Structure):
    _fields_ = [
        ("attributes", wintypes.DWORD),
        ("creation", wintypes.FILETIME),
        ("access", wintypes.FILETIME),
        ("write", wintypes.FILETIME),
        ("volume", wintypes.DWORD),
        ("size_high", wintypes.DWORD),
        ("size_low", wintypes.DWORD),
        ("links", wintypes.DWORD),
        ("index_high", wintypes.DWORD),
        ("index_low", wintypes.DWORD),
    ]


class _RenameInfo(ctypes.Structure):
    _fields_ = [
        ("replace", ctypes.c_ubyte),
        ("root", wintypes.HANDLE),
        ("name_length", wintypes.DWORD),
        ("name", wintypes.WCHAR * 1),
    ]


class _DispositionInfo(ctypes.Structure):
    _fields_ = [("delete", ctypes.c_ubyte)]


class WindowsWorkspaceAccess:
    """Pin workspace directory handles and perform bounded, no-reparse I/O."""

    INVALID = ctypes.c_void_p(-1).value
    DIRECTORY = 0x10
    REPARSE = 0x400
    DEVICE = 0x40
    LIST_DIRECTORY = 0x1
    READ_ATTRIBUTES = 0x80
    GENERIC_READ = 0x80000000
    GENERIC_WRITE = 0x40000000
    DELETE = 0x00010000
    SHARE_READ = 0x1
    SHARE_WRITE = 0x2
    SHARE_DELETE = 0x4
    OPEN_EXISTING = 3
    CREATE_NEW = 1
    OPEN_REPARSE = 0x00200000
    BACKUP_SEMANTICS = 0x02000000
    SEQUENTIAL_SCAN = 0x08000000

    def __init__(self, workspace: str | Path, max_file_bytes: int) -> None:
        if os.name != "nt":
            raise RuntimeError("WindowsWorkspaceAccess is available only on Windows.")
        self.workspace = Path(workspace).absolute()
        self.max_file_bytes = max_file_bytes
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.create_file = self.kernel32.CreateFileW
        self.create_file.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        self.create_file.restype = wintypes.HANDLE
        self.get_info = self.kernel32.GetFileInformationByHandle
        self.get_info.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Info)]
        self.get_info.restype = wintypes.BOOL
        self.get_final = self.kernel32.GetFinalPathNameByHandleW
        self.get_final.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
        self.get_final.restype = wintypes.DWORD
        self.close_handle = self.kernel32.CloseHandle
        self.close_handle.argtypes = [wintypes.HANDLE]
        self.close_handle.restype = wintypes.BOOL
        self.create_directory = self.kernel32.CreateDirectoryW
        self.create_directory.argtypes = [wintypes.LPCWSTR, wintypes.LPVOID]
        self.create_directory.restype = wintypes.BOOL
        self.set_file_info = self.kernel32.SetFileInformationByHandle
        self.set_file_info.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
        self.set_file_info.restype = wintypes.BOOL

    @staticmethod
    def _long_path(path: str | Path) -> str:
        value = ntpath.abspath(str(path))
        if value.startswith("\\\\?\\") or value.startswith("\\\\.\\"):
            return value
        if value.startswith("\\\\"):
            return "\\\\?\\UNC\\" + value.lstrip("\\")
        return "\\\\?\\" + value

    @staticmethod
    def _normal(path: str) -> str:
        if path.startswith("\\\\?\\UNC\\"):
            path = "\\\\" + path[8:]
        elif path.startswith("\\\\?\\"):
            path = path[4:]
        return ntpath.normcase(ntpath.normpath(path))

    def _error(self, message: str) -> OSError:
        code = ctypes.get_last_error()
        if code in (2, 3):
            return FileNotFoundError(code, message)
        if code == 5:
            return PermissionError(code, message)
        return OSError(code, message)

    def _info(self, handle: int) -> _Info:
        info = _Info()
        if not self.get_info(handle, ctypes.byref(info)):
            raise self._error("Nie można odczytać metadanych uchwytu Windows.")
        return info

    def _final_path(self, handle: int) -> str:
        buffer = ctypes.create_unicode_buffer(32768)
        length = self.get_final(handle, buffer, len(buffer), 0)
        if not length or length >= len(buffer):
            raise self._error("Nie można ustalić końcowej ścieżki uchwytu Windows.")
        return self._normal(buffer.value)

    def _open_directory(self, path: Path, expected: str) -> tuple[int, str]:
        handle = self.create_file(
            self._long_path(path), self.LIST_DIRECTORY | self.READ_ATTRIBUTES | 0x2 | 0x40,
            self.SHARE_READ | self.SHARE_WRITE, None, self.OPEN_EXISTING,
            self.OPEN_REPARSE | self.BACKUP_SEMANTICS, None,
        )
        if handle == self.INVALID:
            raise self._error("Nie można bezpiecznie otworzyć katalogu workspace.")
        try:
            info = self._info(handle)
            if info.attributes & self.REPARSE:
                raise PermissionError("Katalog workspace zawiera punkt ponownej analizy.")
            if not info.attributes & self.DIRECTORY:
                raise NotADirectoryError("Element ścieżki workspace nie jest katalogiem.")
            final = self._final_path(handle)
            if final != self._normal(expected):
                raise PermissionError("Katalog workspace zmienił położenie podczas otwierania.")
            return handle, final
        except BaseException:
            self.close_handle(handle)
            raise

    @staticmethod
    def _validate_parts(parts: tuple[str, ...]) -> None:
        if not isinstance(parts, tuple):
            raise ValueError("Ścieżka workspace musi być krotką segmentów.")
        reserved = {
            "con", "prn", "aux", "nul",
            *(f"com{i}" for i in range(1, 10)),
            *(f"lpt{i}" for i in range(1, 10)),
            "com¹", "com²", "com³", "lpt¹", "lpt²", "lpt³",
        }
        for part in parts:
            if (
                not isinstance(part, str) or not part or part in {".", ".."}
                or len(part) > 255 or part.endswith((" ", "."))
                or any(char in part for char in ("\\", "/", ":", "\x00"))
                or part.split(".", 1)[0].casefold() in reserved
                or any(ord(char) < 32 or ord(char) == 127 or 0xD800 <= ord(char) <= 0xDFFF for char in part)
                or ntpath.isabs(part) or ntpath.splitdrive(part)[0]
            ):
                raise PermissionError("Segment ścieżki nie jest bezpieczną nazwą pliku Windows.")

    def _open_chain(self, parts: tuple[str, ...], *, create: bool) -> tuple[list[int], Path, str]:
        self._validate_parts(parts)
        root = self.workspace
        handle, final = self._open_directory(root, str(root))
        handles = [handle]
        current = root
        try:
            for part in parts:
                candidate = current / part
                if create and not self.create_directory(self._long_path(candidate), None):
                    code = ctypes.get_last_error()
                    if code != 183:
                        ctypes.set_last_error(code)
                        raise self._error("Nie można utworzyć katalogu workspace.")
                child, child_final = self._open_directory(candidate, ntpath.join(final, part))
                handles.append(child)
                current, final = candidate, child_final
            return handles, current, final
        except BaseException:
            self._close_all(handles)
            raise

    def _close_all(self, handles: list[int]) -> None:
        for handle in reversed(handles):
            if handle not in (None, self.INVALID):
                self.close_handle(handle)

    def _open_leaf(self, parent: Path, parent_final: str, name: str, access: int, share: int, disposition: int, flags: int) -> int:
        handle = self.create_file(
            self._long_path(parent / name), access, share, None, disposition,
            flags | self.OPEN_REPARSE, None,
        )
        if handle == self.INVALID:
            raise self._error("Nie można bezpiecznie otworzyć pliku workspace.")
        try:
            info = self._info(handle)
            if info.attributes & self.REPARSE:
                raise PermissionError("Pliki workspace nie mogą być punktami ponownej analizy.")
            if info.attributes & (self.DIRECTORY | self.DEVICE):
                raise PermissionError("Dozwolone są wyłącznie zwykłe pliki.")
            if self._final_path(handle) != self._normal(ntpath.join(parent_final, name)):
                raise PermissionError("Plik workspace wskazuje poza przypięty katalog.")
            if info.links != 1:
                raise PermissionError("Pliki workspace nie mogą mieć wielu dowiązań.")
            return handle
        except BaseException:
            self.close_handle(handle)
            raise

    @staticmethod
    def _identity(info: _Info) -> tuple[int, ...]:
        return (info.volume, info.index_high, info.index_low, info.size_high, info.size_low,
                info.write.dwHighDateTime, info.write.dwLowDateTime, info.attributes, info.links)

    def read_bytes(self, parts: tuple[str, ...]) -> bytes:
        import msvcrt
        self._validate_parts(parts)
        if not parts:
            raise IsADirectoryError("Ścieżka wskazuje katalog workspace.")
        handles, parent, parent_final = self._open_chain(parts[:-1], create=False)
        file_handle = descriptor = None
        try:
            file_handle = self._open_leaf(parent, parent_final, parts[-1], self.GENERIC_READ,
                                          self.SHARE_READ, self.OPEN_EXISTING, self.SEQUENTIAL_SCAN)
            before = self._info(file_handle)
            size = (before.size_high << 32) | before.size_low
            if size > self.max_file_bytes:
                raise ValueError(f"Plik przekracza limit {self.max_file_bytes} bajtów.")
            descriptor = msvcrt.open_osfhandle(file_handle, os.O_RDONLY | os.O_BINARY)
            file_handle = None
            with os.fdopen(descriptor, "rb") as stream:
                descriptor = None
                pinned = msvcrt.get_osfhandle(stream.fileno())
                opened = self._info(pinned)
                if self._identity(before) != self._identity(opened):
                    raise ValueError("Plik zmienił się podczas otwierania.")
                data = stream.read(self.max_file_bytes + 1)
                after = self._info(pinned)
                if len(data) != size or len(data) > self.max_file_bytes or self._identity(opened) != self._identity(after):
                    raise ValueError("Plik zmienił się lub przekroczył limit podczas odczytu.")
                return data
        finally:
            if descriptor is not None:
                os.close(descriptor)
            if file_handle is not None:
                self.close_handle(file_handle)
            self._close_all(handles)

    def write_bytes(self, parts: tuple[str, ...], content: bytes) -> None:
        import msvcrt
        self._validate_parts(parts)
        if not parts:
            raise IsADirectoryError("Ścieżka wskazuje katalog workspace.")
        handles, parent, parent_final = self._open_chain(parts[:-1], create=True)
        parent_handle = handles[-1]
        temporary = ".astra-" + os.urandom(16).hex() + ".tmp"
        temporary_handle = descriptor = None
        renamed = False
        try:
            temporary_handle = self._open_leaf(
                parent, parent_final, temporary,
                self.GENERIC_WRITE | self.DELETE | self.READ_ATTRIBUTES,
                self.SHARE_READ, self.CREATE_NEW, self.SEQUENTIAL_SCAN,
            )
            descriptor = msvcrt.open_osfhandle(temporary_handle, os.O_WRONLY | os.O_BINARY)
            temporary_handle = None
            view = memoryview(content)
            while view:
                count = os.write(descriptor, view)
                if count <= 0:
                    raise OSError("Nie udało się zapisać pełnej zawartości pliku.")
                view = view[count:]
            os.fsync(descriptor)

            target_handle = self.create_file(
                self._long_path(parent / parts[-1]), self.READ_ATTRIBUTES,
                self.SHARE_READ | self.SHARE_WRITE | self.SHARE_DELETE,
                None, self.OPEN_EXISTING, self.OPEN_REPARSE, None,
            )
            if target_handle != self.INVALID:
                try:
                    info = self._info(target_handle)
                    if info.attributes & (self.REPARSE | self.DIRECTORY | self.DEVICE) or info.links != 1:
                        raise PermissionError("Zapis do punktów ponownej analizy i plików specjalnych jest zabroniony.")
                    if self._final_path(target_handle) != self._normal(ntpath.join(parent_final, parts[-1])):
                        raise PermissionError("Plik docelowy wskazuje poza przypięty katalog.")
                finally:
                    self.close_handle(target_handle)
            else:
                code = ctypes.get_last_error()
                if code not in (2, 3):
                    ctypes.set_last_error(code)
                    raise self._error("Nie można sprawdzić pliku docelowego.")

            destination = self._long_path(parent / parts[-1])
            encoded_name = destination.encode("utf-16-le")
            offset = _RenameInfo.name.offset
            buffer = ctypes.create_string_buffer(offset + len(encoded_name) + 2)
            rename = ctypes.cast(buffer, ctypes.POINTER(_RenameInfo)).contents
            rename.replace = 1
            # Win32 FileRenameInfo is more reliable with an absolute path and NULL RootDirectory.
            # The complete parent chain remains pinned without FILE_SHARE_DELETE.
            rename.root = None
            rename.name_length = len(encoded_name)
            ctypes.memmove(ctypes.addressof(buffer) + offset, encoded_name, len(encoded_name))
            raw = msvcrt.get_osfhandle(descriptor)
            if not self.set_file_info(raw, 3, buffer, len(buffer)):
                raise self._error("Nie udało się atomowo zastąpić pliku workspace.")
            renamed = True
        finally:
            if descriptor is not None:
                if not renamed:
                    raw = msvcrt.get_osfhandle(descriptor)
                    disposition = _DispositionInfo(1)
                    self.set_file_info(raw, 4, ctypes.byref(disposition), ctypes.sizeof(disposition))
                os.close(descriptor)
            if temporary_handle is not None:
                disposition = _DispositionInfo(1)
                self.set_file_info(temporary_handle, 4, ctypes.byref(disposition), ctypes.sizeof(disposition))
                self.close_handle(temporary_handle)
            self._close_all(handles)

    def list_files(self, parts: tuple[str, ...], *, limit: int, scan_limit: int) -> tuple[list[dict[str, object]], bool]:
        handles, directory, _ = self._open_chain(parts, create=False)
        entries: list[dict[str, object]] = []
        truncated = False
        try:
            with os.scandir(self._long_path(directory)) as iterator:
                for scanned, entry in enumerate(iterator, start=1):
                    if scanned > scan_limit:
                        truncated = True
                        break
                    try:
                        if entry.is_file(follow_symlinks=False):
                            entries.append({"name": entry.name, "type": "file",
                                            "size_bytes": entry.stat(follow_symlinks=False).st_size})
                        elif entry.is_dir(follow_symlinks=False):
                            entries.append({"name": entry.name, "type": "directory", "size_bytes": None})
                    except OSError:
                        continue
                    if len(entries) >= limit:
                        truncated = True
                        break
        finally:
            self._close_all(handles)
        return entries, truncated
