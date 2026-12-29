from __future__ import annotations

import heapq
import math
import os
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
        # psutil maps Process.terminate() to TerminateProcess on Windows, which
        # forcibly kills the target rather than requesting a graceful shutdown.
        # This manager promises never to force-kill, so fail closed until a
        # handle-bound WM_CLOSE implementation with platform tests is available.
        if getattr(os, "name", None) == "nt":
            raise PermissionError(
                "Kończenie procesów w Windows jest tymczasowo zablokowane: "
                "psutil używa wymuszonego zakończenia procesu."
            )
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
