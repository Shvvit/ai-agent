from __future__ import annotations

import heapq
import math
import os
import time
from dataclasses import dataclass

import psutil


@dataclass(frozen=True)
class ProcessInfo:
    pid: int
    name: str
    username: str
    create_time: float
    memory_percent: float


@dataclass(frozen=True)
class ProcessStopResult:
    pid: int
    terminated: bool
    message: str


_PROTECTED_NAMES = {
    "system", "system idle process", "registry", "smss.exe", "csrss.exe",
    "wininit.exe", "services.exe", "lsass.exe", "svchost.exe",
    "launchd", "kernel_task", "systemd", "init",
}


def _current_username() -> str:
    try:
        username = psutil.Process(os.getpid()).username()
    except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess) as exc:
        raise PermissionError("Nie można bezpiecznie ustalić konta bieżącego procesu.") from exc
    if not isinstance(username, str) or not username.strip():
        raise PermissionError("System nie zwrócił konta bieżącego procesu.")
    return username



def _request_windows_process_close(pid: int, expected_create_time: float, *, timeout_ms: int = 1000) -> bool:
    """Send WM_CLOSE only to top-level windows owned by the verified process instance.

    Both the target and each HWND owner are checked through process handles and
    GetProcessTimes. No TerminateProcess/psutil.terminate fallback is permitted.
    """
    if os.name != "nt":
        raise OSError("Windows API niedostępne na tym systemie.")
    if isinstance(timeout_ms, bool) or not isinstance(timeout_ms, int) or not 100 <= timeout_ms <= 5000:
        raise ValueError("Nieprawidłowy limit czasu WM_CLOSE.")

    import ctypes
    from ctypes import wintypes

    class FILETIME(ctypes.Structure):
        _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.GetProcessTimes.argtypes = [
        wintypes.HANDLE, ctypes.POINTER(FILETIME), ctypes.POINTER(FILETIME),
        ctypes.POINTER(FILETIME), ctypes.POINTER(FILETIME),
    ]
    kernel32.GetProcessTimes.restype = wintypes.BOOL
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.SendMessageTimeoutW.argtypes = [
        wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
        wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t),
    ]
    user32.SendMessageTimeoutW.restype = ctypes.c_size_t

    process_query_limited_information = 0x1000
    synchronize = 0x00100000
    wait_timeout = 0x00000102
    wm_close = 0x0010
    smto_block = 0x0001
    smto_abortifhung = 0x0002

    def creation_time(handle) -> float:
        created, exited, kernel, user = FILETIME(), FILETIME(), FILETIME(), FILETIME()
        if not kernel32.GetProcessTimes(
            handle, ctypes.byref(created), ctypes.byref(exited),
            ctypes.byref(kernel), ctypes.byref(user),
        ):
            raise OSError(ctypes.get_last_error(), "Nie można zweryfikować tożsamości procesu.")
        ticks = (int(created.dwHighDateTime) << 32) | int(created.dwLowDateTime)
        return ticks / 10_000_000 - 11_644_473_600

    access = process_query_limited_information | synchronize
    target = kernel32.OpenProcess(access, False, pid)
    if not target:
        raise OSError(ctypes.get_last_error(), "Nie można otworzyć uchwytu procesu.")
    try:
        if abs(creation_time(target) - expected_create_time) > 0.02:
            raise OSError("Tożsamość procesu zmieniła się przed WM_CLOSE.")
        if kernel32.WaitForSingleObject(target, 0) != wait_timeout:
            raise OSError("Proces zakończył się przed WM_CLOSE.")

        # Bound both the number of target windows and total time spent in native
        # callbacks. A process can own many windows and each synchronous close
        # request may consume its full timeout.
        max_target_windows = 16
        deadline = time.monotonic() + 5.0
        state = {"sent": False, "error": None, "visited": 0, "bounded": False}

        @callback_type
        def visit_window(hwnd, _):
            try:
                owner_pid = wintypes.DWORD()
                if not user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner_pid)):
                    return True
                if int(owner_pid.value) != pid:
                    return True
                state["visited"] += 1
                if state["visited"] > max_target_windows or time.monotonic() >= deadline:
                    state["bounded"] = True
                    return False
                # A PID can be reused between enumeration and delivery. Verify the
                # HWND owner's creation time through a fresh process handle.
                owner = kernel32.OpenProcess(access, False, int(owner_pid.value))
                if not owner:
                    return True
                try:
                    if abs(creation_time(owner) - expected_create_time) > 0.02:
                        return True
                    if kernel32.WaitForSingleObject(owner, 0) != wait_timeout:
                        return True
                    if kernel32.WaitForSingleObject(target, 0) != wait_timeout:
                        return False
                    # Re-read the HWND owner immediately before dispatch. Windows
                    # does not expose an atomic HWND-owner-check + message operation,
                    # so this narrows (but cannot eliminate) the HWND reuse race.
                    current_owner_pid = wintypes.DWORD()
                    if not user32.GetWindowThreadProcessId(hwnd, ctypes.byref(current_owner_pid)):
                        return True
                    if int(current_owner_pid.value) != pid:
                        return True
                    remaining_ms = int((deadline - time.monotonic()) * 1000)
                    if remaining_ms <= 0:
                        state["bounded"] = True
                        return False
                    message_result = ctypes.c_size_t()
                    delivered = user32.SendMessageTimeoutW(
                        hwnd, wm_close, 0, 0,
                        smto_block | smto_abortifhung, min(timeout_ms, remaining_ms),
                        ctypes.byref(message_result),
                    )
                    if delivered:
                        state["sent"] = True
                    return True
                finally:
                    kernel32.CloseHandle(owner)
            except Exception:
                state["error"] = True
                return False

        if not user32.EnumWindows(visit_window, 0):
            if state["error"]:
                raise OSError("Nie udało się bezpiecznie zweryfikować okien procesu.")
            if not state["bounded"]:
                raise OSError(ctypes.get_last_error(), "EnumWindows nie powiodło się.")
        if state["error"]:
            raise OSError("Nie udało się bezpiecznie zweryfikować okien procesu.")
        return bool(state["sent"])
    finally:
        kernel32.CloseHandle(target)

def _same_user(process_username: str, current_username: str) -> bool:
    # Preserve Windows domain/realm: DOMAIN_A\\user must not match DOMAIN_B\\user.
    return process_username.strip().casefold() == current_username.strip().casefold()


class ManagedComputer:
    """Small cross-platform process manager; no shell, command execution or forced kills."""

    def __init__(self, *, approval_check, wait_seconds: float = 3.0) -> None:
        if not callable(approval_check):
            raise ValueError("Wymagana jest kontrola jednorazowych zgód.")
        if isinstance(wait_seconds, bool) or not isinstance(wait_seconds, (int, float)):
            raise ValueError("wait_seconds musi być liczbą.")
        if not math.isfinite(float(wait_seconds)) or not 0.1 <= wait_seconds <= 10:
            raise ValueError("wait_seconds musi mieścić się w zakresie 0.1–10.")
        self.approval_check = approval_check
        self.wait_seconds = float(wait_seconds)

    def list_processes(self, limit: int = 50) -> list[ProcessInfo]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 200:
            raise ValueError("Limit procesów musi mieścić się w zakresie 1–200.")
        current_user = _current_username()

        def candidates():
            for proc in psutil.process_iter(["pid", "name", "username", "create_time", "memory_percent"]):
                try:
                    info = proc.info
                    name = info.get("name") or "unknown"
                    username = info.get("username") or ""
                    created = float(info.get("create_time"))
                    memory = float(info.get("memory_percent") or 0.0)
                    if not math.isfinite(created) or not math.isfinite(memory):
                        continue
                    if not username or not _same_user(username, current_user):
                        continue
                    yield ProcessInfo(
                        pid=int(info["pid"]), name=str(name)[:160],
                        username=str(username)[:160], create_time=created,
                        memory_percent=max(0.0, memory),
                    )
                except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess, KeyError, TypeError, ValueError):
                    continue

        # Keep only the requested top-N in memory; avoid retaining and sorting
        # every process on machines with unusually large process tables.
        return heapq.nlargest(
            limit, candidates(), key=lambda item: (item.memory_percent, item.pid)
        )

    def get_process(self, pid: int) -> ProcessInfo:
        if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
            raise ValueError("PID musi być dodatnią liczbą całkowitą.")
        try:
            process = psutil.Process(pid)
            username = process.username()
            if not isinstance(username, str) or not username or not _same_user(username, _current_username()):
                raise PermissionError("Dostęp jest ograniczony do procesów bieżącego użytkownika.")
            created = float(process.create_time())
            memory = float(process.memory_percent())
            if not math.isfinite(created) or not math.isfinite(memory):
                raise RuntimeError("System zwrócił nieprawidłowe dane procesu.")
            return ProcessInfo(
                pid=process.pid,
                name=str(process.name() or "unknown")[:160],
                username=username[:160],
                create_time=created,
                memory_percent=max(0.0, memory),
            )
        except (psutil.NoSuchProcess, psutil.ZombieProcess) as exc:
            raise RuntimeError("Proces już nie istnieje.") from exc
        except psutil.AccessDenied as exc:
            raise PermissionError("System odmówił dostępu do danych procesu.") from exc

    def terminate_process(
        self, pid: int, expected_create_time: float, approval_token: str
    ) -> ProcessStopResult:
        if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 4:
            raise ValueError("PID jest nieprawidłowy lub chroniony.")
        if not isinstance(approval_token, str) or not approval_token or len(approval_token) > 256 or any(
            ord(char) < 33 or ord(char) == 127 for char in approval_token
        ):
            raise PermissionError("Nieprawidłowy token jednorazowej zgody.")
        if isinstance(expected_create_time, bool) or not isinstance(expected_create_time, (int, float)):
            raise ValueError("Nieprawidłowy znacznik czasu procesu.")
        expected = float(expected_create_time)
        if not math.isfinite(expected) or expected <= 0:
            raise ValueError("Nieprawidłowy znacznik czasu procesu.")
        try:
            current_username = _current_username()
            process = psutil.Process(pid)
            created = float(process.create_time())
            if not math.isfinite(created) or abs(created - expected) > 0.001:
                raise RuntimeError("Proces zakończył się lub PID został ponownie użyty; odśwież listę.")
            if process.pid == os.getpid():
                raise PermissionError("Astra nie może zakończyć własnego procesu.")
            name = (process.name() or "").casefold()
            if name in _PROTECTED_NAMES:
                raise PermissionError("Proces systemowy jest chroniony.")
            username = process.username()
            if not isinstance(username, str) or not username or not _same_user(username, current_username):
                raise PermissionError("Można kończyć wyłącznie procesy bieżącego użytkownika.")
            action = f"terminate_process:{pid}:{created:.6f}"
            try:
                approved = self.approval_check(approval_token, action)
            except Exception:
                raise PermissionError("Nie można zweryfikować jednorazowej zgody; operacja zablokowana.") from None
            if approved is not True:
                raise PermissionError("Brak ważnej jednorazowej zgody na zakończenie procesu.")
            # Re-open by PID after approval: the original process may have exited
            # while the user was confirming, allowing the PID to be reused. Recheck
            # all security-relevant identity fields, not only the creation time.
            process = psutil.Process(pid)
            current_created = float(process.create_time())
            current_name = (process.name() or "").casefold()
            current_owner = process.username()
            if (
                not math.isfinite(current_created)
                or abs(current_created - expected) > 0.001
                or not process.is_running()
            ):
                raise RuntimeError("Proces zmienił się podczas potwierdzania; odśwież listę.")
            if current_name in _PROTECTED_NAMES:
                raise PermissionError("Proces stał się procesem systemowym podczas potwierdzania; operacja zablokowana.")
            if not isinstance(current_owner, str) or not current_owner or not _same_user(current_owner, current_username):
                raise PermissionError("Właściciel procesu zmienił się podczas potwierdzania; operacja zablokowana.")
            if getattr(os, "name", None) == "nt":
                try:
                    requested = _request_windows_process_close(pid, expected, timeout_ms=1000)
                except OSError:
                    raise PermissionError(
                        "Nie można bezpiecznie wysłać WM_CLOSE do zweryfikowanego procesu; operacja zablokowana."
                    ) from None
                if not requested:
                    return ProcessStopResult(
                        pid, False, "Proces nie ma zweryfikowanego okna aplikacji; nie wymuszono zakończenia."
                    )
            else:
                process.terminate()
            try:
                process.wait(timeout=self.wait_seconds)
                return ProcessStopResult(pid, True, "Proces zakończono.")
            except psutil.TimeoutExpired:
                return ProcessStopResult(pid, False, "Proces nie zakończył się w limicie; nie wymuszono zabicia.")
        except (psutil.NoSuchProcess, psutil.ZombieProcess) as exc:
            raise RuntimeError("Proces już nie istnieje.") from exc
        except psutil.AccessDenied as exc:
            raise PermissionError("System odmówił dostępu do procesu; niczego nie wymuszono.") from exc
