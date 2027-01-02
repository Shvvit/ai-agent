from __future__ import annotations


import psutil
import pytest
from types import SimpleNamespace

import tools.managed_computer as managed_computer
from tools.managed_computer import ManagedComputer


@pytest.fixture(autouse=True)
def stable_fake_host_pid(monkeypatch):
    # GitHub-hosted containers can themselves run as PID 2222. Tests use 2222
    # as a fake target PID, so isolate the module's OS identity from the runner.
    monkeypatch.setattr(managed_computer, "os", SimpleNamespace(getpid=lambda: 999999))


class FakeProcess:
    def __init__(self, pid=2222, *, name="editor.exe", username=None, created=1234.5, wait_error=None):
        self.pid = pid
        self._name = name
        self._username = username or "current-user"
        self._created = created
        self.wait_error = wait_error
        self.terminated = False

    def create_time(self):
        return self._created

    def name(self):
        return self._name

    def username(self):
        return self._username

    def is_running(self):
        return True

    def terminate(self):
        self.terminated = True

    def wait(self, timeout):
        if self.wait_error:
            raise self.wait_error


def test_process_termination_requires_action_bound_approval(monkeypatch):
    process = FakeProcess()
    monkeypatch.setattr("tools.managed_computer.psutil.Process", lambda pid: process)
    expected_action = "terminate_process:2222:1234.500000"
    seen = []
    computer = ManagedComputer(approval_check=lambda token, action: seen.append((token, action)) or token == "ok")
    result = computer.terminate_process(2222, 1234.5, "ok")
    assert result.terminated
    assert process.terminated
    assert seen == [("ok", expected_action)]


def test_process_termination_rejects_pid_reuse(monkeypatch):
    process = FakeProcess(created=9999.0)
    monkeypatch.setattr("tools.managed_computer.psutil.Process", lambda pid: process)
    computer = ManagedComputer(approval_check=lambda token, action: True)
    with pytest.raises(RuntimeError, match="PID został ponownie użyty"):
        computer.terminate_process(2222, 1234.5, "ok")
    assert not process.terminated


def test_process_termination_rejects_protected_system_process(monkeypatch):
    process = FakeProcess(name="services.exe")
    monkeypatch.setattr("tools.managed_computer.psutil.Process", lambda pid: process)
    computer = ManagedComputer(approval_check=lambda token, action: True)
    with pytest.raises(PermissionError, match="systemowy"):
        computer.terminate_process(2222, 1234.5, "ok")
    assert not process.terminated


def test_process_termination_rejects_other_users_process(monkeypatch):
    monkeypatch.setattr("tools.managed_computer._current_username", lambda: "current-user")
    process = FakeProcess(username="another-user")
    monkeypatch.setattr("tools.managed_computer.psutil.Process", lambda pid: process)
    computer = ManagedComputer(approval_check=lambda token, action: True)
    with pytest.raises(PermissionError, match="bieżącego użytkownika"):
        computer.terminate_process(2222, 1234.5, "ok")
    assert not process.terminated


def test_process_termination_does_not_force_kill_on_timeout(monkeypatch):
    process = FakeProcess(wait_error=psutil.TimeoutExpired(0.1, pid=2222))
    monkeypatch.setattr("tools.managed_computer.psutil.Process", lambda pid: process)
    computer = ManagedComputer(approval_check=lambda token, action: True, wait_seconds=0.1)
    result = computer.terminate_process(2222, 1234.5, "ok")
    assert not result.terminated
    assert process.terminated


@pytest.mark.parametrize("pid", [0, 1, 2, 4, True, "2222"])
def test_process_termination_rejects_invalid_or_protected_pid(pid):
    computer = ManagedComputer(approval_check=lambda token, action: True)
    with pytest.raises(ValueError):
        computer.terminate_process(pid, 1234.5, "ok")


def test_process_manager_bounds_listing_limit():
    computer = ManagedComputer(approval_check=lambda token, action: True)
    with pytest.raises(ValueError):
        computer.list_processes(201)


def test_process_termination_rejects_missing_approval(monkeypatch):
    process = FakeProcess()
    monkeypatch.setattr("tools.managed_computer.psutil.Process", lambda pid: process)
    computer = ManagedComputer(approval_check=lambda token, action: False)
    with pytest.raises(PermissionError, match="jednorazowej zgody"):
        computer.terminate_process(2222, 1234.5, "invalid")
    assert not process.terminated


def test_process_termination_rejects_invalid_timestamp(monkeypatch):
    computer = ManagedComputer(approval_check=lambda token, action: True)
    with pytest.raises(ValueError):
        computer.terminate_process(2222, float("nan"), "ok")


def test_process_manager_requires_bounded_wait():
    with pytest.raises(ValueError):
        ManagedComputer(approval_check=lambda token, action: True, wait_seconds=0)


def test_process_manager_converts_os_access_denied(monkeypatch):
    process = FakeProcess()
    process.terminate = lambda: (_ for _ in ()).throw(psutil.AccessDenied(pid=2222))
    monkeypatch.setattr("tools.managed_computer.psutil.Process", lambda pid: process)
    computer = ManagedComputer(approval_check=lambda token, action: True)
    with pytest.raises(PermissionError, match="System odmówił"):
        computer.terminate_process(2222, 1234.5, "ok")


def test_process_termination_revalidates_pid_after_approval(monkeypatch):
    process = FakeProcess()
    monkeypatch.setattr("tools.managed_computer.psutil.Process", lambda pid: process)

    def approval(token, action):
        process._created = 9999.0
        return True

    computer = ManagedComputer(approval_check=approval)
    with pytest.raises(RuntimeError, match="zmienił się podczas potwierdzania"):
        computer.terminate_process(2222, 1234.5, "ok")
    assert not process.terminated


def test_get_process_allows_lookup_outside_top_process_list(monkeypatch):
    process = FakeProcess(pid=9876)
    process.memory_percent = lambda: 1.25
    monkeypatch.setattr("tools.managed_computer.psutil.Process", lambda pid: process)
    computer = ManagedComputer(approval_check=lambda token, action: True)
    info = computer.get_process(9876)
    assert info.pid == 9876
    assert info.name == "editor.exe"
    assert info.memory_percent == 1.25


def test_get_process_rejects_other_users(monkeypatch):
    monkeypatch.setattr("tools.managed_computer._current_username", lambda: "current-user")
    process = FakeProcess(username="another-user")
    monkeypatch.setattr("tools.managed_computer.psutil.Process", lambda pid: process)
    computer = ManagedComputer(approval_check=lambda token, action: True)
    with pytest.raises(PermissionError, match="bieżącego użytkownika"):
        computer.get_process(9876)


def test_get_process_rejects_invalid_pid():
    computer = ManagedComputer(approval_check=lambda token, action: True)
    with pytest.raises(ValueError):
        computer.get_process(True)


def test_process_manager_does_not_collapse_windows_domains(monkeypatch):
    monkeypatch.setattr("tools.managed_computer._current_username", lambda: r"DOMAIN_A\operator")
    process = FakeProcess(username=r"DOMAIN_B\operator")
    monkeypatch.setattr("tools.managed_computer.psutil.Process", lambda pid: process)
    computer = ManagedComputer(approval_check=lambda token, action: True)
    with pytest.raises(PermissionError, match="bieżącego użytkownika"):
        computer.get_process(9876)


def test_process_listing_keeps_only_top_n_same_user_processes(monkeypatch):
    class ListedProcess:
        def __init__(self, info):
            self.info = info

    entries = [
        ListedProcess({
            "pid": pid,
            "name": f"app-{pid}.exe",
            "username": "current-user",
            "create_time": 1000.0 + pid,
            "memory_percent": float(pid) / 10,
        })
        for pid in range(10, 510)
    ]
    entries.append(ListedProcess({
        "pid": 9999,
        "name": "other-user.exe",
        "username": "different-user",
        "create_time": 9999.0,
        "memory_percent": 99.0,
    }))
    monkeypatch.setattr("tools.managed_computer._current_username", lambda: "current-user")
    monkeypatch.setattr("tools.managed_computer.psutil.process_iter", lambda attrs: iter(entries))

    computer = ManagedComputer(approval_check=lambda token, action: True)
    listed = computer.list_processes(limit=5)

    assert len(listed) == 5
    assert [item.pid for item in listed] == [509, 508, 507, 506, 505]
    assert all(item.username == "current-user" for item in listed)



def test_process_termination_rejects_astra_own_pid(monkeypatch):
    process = FakeProcess(pid=2222)
    monkeypatch.setattr(managed_computer, "os", SimpleNamespace(getpid=lambda: 2222))
    monkeypatch.setattr("tools.managed_computer.psutil.Process", lambda pid: process)
    computer = ManagedComputer(approval_check=lambda token, action: True)
    with pytest.raises(PermissionError, match="własnego procesu"):
        computer.terminate_process(2222, 1234.5, "ok")
    assert not process.terminated


@pytest.mark.parametrize("token", [None, "", "bad\n token", "x" * 257])
def test_process_termination_rejects_invalid_approval_tokens(token):
    computer = ManagedComputer(approval_check=lambda token, action: True)
    with pytest.raises(PermissionError, match="token"):
        computer.terminate_process(2222, 1234.5, token)


def test_process_termination_fails_closed_when_approval_callback_raises(monkeypatch):
    process = FakeProcess()
    monkeypatch.setattr("tools.managed_computer.psutil.Process", lambda pid: process)

    def broken_approval(token, action):
        raise RuntimeError("sensitive callback details")

    computer = ManagedComputer(approval_check=broken_approval)
    with pytest.raises(PermissionError, match="zablokowana") as error:
        computer.terminate_process(2222, 1234.5, "ok")
    assert "sensitive callback details" not in str(error.value)
    assert not process.terminated


def test_process_termination_rechecks_owner_after_approval(monkeypatch):
    original = FakeProcess()
    replacement = FakeProcess(username="another-user")
    calls = iter((original, replacement))
    monkeypatch.setattr("tools.managed_computer._current_username", lambda: "current-user")
    monkeypatch.setattr("tools.managed_computer.psutil.Process", lambda pid: next(calls))
    computer = ManagedComputer(approval_check=lambda token, action: True)

    with pytest.raises(PermissionError, match="Właściciel procesu zmienił się"):
        computer.terminate_process(2222, 1234.5, "ok")
    assert not original.terminated
    assert not replacement.terminated


def test_process_termination_rechecks_protected_name_after_approval(monkeypatch):
    original = FakeProcess()
    replacement = FakeProcess(name="services.exe")
    calls = iter((original, replacement))
    monkeypatch.setattr("tools.managed_computer._current_username", lambda: "current-user")
    monkeypatch.setattr("tools.managed_computer.psutil.Process", lambda pid: next(calls))
    computer = ManagedComputer(approval_check=lambda token, action: True)

    with pytest.raises(PermissionError, match="procesem systemowym podczas potwierdzania"):
        computer.terminate_process(2222, 1234.5, "ok")
    assert not original.terminated
    assert not replacement.terminated


def test_windows_process_termination_requests_graceful_close_after_approval(monkeypatch):
    monkeypatch.setattr(managed_computer.os, "name", "nt", raising=False)
    monkeypatch.setattr(managed_computer, "_current_username", lambda: "current-user")
    process = FakeProcess()
    monkeypatch.setattr(managed_computer.psutil, "Process", lambda pid: process)
    requests = []
    monkeypatch.setattr(
        managed_computer, "_request_windows_process_close",
        lambda pid, created, timeout_ms: requests.append((pid, created, timeout_ms)) or True,
    )
    approvals = []
    computer = ManagedComputer(
        approval_check=lambda token, action: approvals.append((token, action)) or True
    )

    result = computer.terminate_process(2222, 1234.5, "ok")

    assert result.terminated is True
    assert process.terminated is False  # WM_CLOSE, never psutil.TerminateProcess
    assert requests == [(2222, 1234.5, 1000)]
    assert approvals == [("ok", "terminate_process:2222:1234.500000")]


def test_windows_process_termination_without_verified_window_fails_safely(monkeypatch):
    monkeypatch.setattr(managed_computer.os, "name", "nt", raising=False)
    monkeypatch.setattr(managed_computer, "_current_username", lambda: "current-user")
    process = FakeProcess()
    monkeypatch.setattr(managed_computer.psutil, "Process", lambda pid: process)
    monkeypatch.setattr(managed_computer, "_request_windows_process_close", lambda *args, **kwargs: False)
    computer = ManagedComputer(approval_check=lambda token, action: True)

    result = computer.terminate_process(2222, 1234.5, "ok")

    assert result.terminated is False
    assert "nie ma zweryfikowanego okna" in result.message
    assert process.terminated is False


def test_windows_process_termination_blocks_unverified_window_identity(monkeypatch):
    monkeypatch.setattr(managed_computer.os, "name", "nt", raising=False)
    monkeypatch.setattr(managed_computer, "_current_username", lambda: "current-user")
    process = FakeProcess()
    monkeypatch.setattr(managed_computer.psutil, "Process", lambda pid: process)
    monkeypatch.setattr(
        managed_computer, "_request_windows_process_close",
        lambda *args, **kwargs: (_ for _ in ()).throw(OSError("sensitive API detail")),
    )
    computer = ManagedComputer(approval_check=lambda token, action: True)

    with pytest.raises(PermissionError, match="operacja zablokowana") as error:
        computer.terminate_process(2222, 1234.5, "ok")
    assert "sensitive API detail" not in str(error.value)
    assert process.terminated is False



def test_windows_native_close_bounds_window_enumeration_and_rechecks_owner(monkeypatch):
    import ctypes

    monkeypatch.setattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE, raising=False)
    sent = []
    owner_checks = []
    opened = []

    class NativeFunction:
        def __init__(self, function):
            self.function = function
            self.argtypes = None
            self.restype = None

        def __call__(self, *args):
            return self.function(*args)

    def open_process(access, inherit, pid):
        opened.append(pid)
        return 100 + len(opened)

    def get_process_times(handle, created, exited, kernel, user):
        ticks = int((1234.5 + 11_644_473_600) * 10_000_000)
        created._obj.dwLowDateTime = ticks & 0xFFFFFFFF
        created._obj.dwHighDateTime = ticks >> 32
        return 1

    def wait_for_single_object(handle, timeout):
        return 0x00000102

    def close_handle(handle):
        return 1

    kernel32 = SimpleNamespace(
        OpenProcess=NativeFunction(open_process),
        GetProcessTimes=NativeFunction(get_process_times),
        WaitForSingleObject=NativeFunction(wait_for_single_object),
        CloseHandle=NativeFunction(close_handle),
    )

    owner_counts = {}

    def get_window_owner(hwnd, owner_pid):
        owner_checks.append(hwnd)
        owner_counts[hwnd] = owner_counts.get(hwnd, 0) + 1
        # Simulate HWND reuse after the initial owner lookup but before dispatch.
        owner_pid._obj.value = 3333 if hwnd is None and owner_counts[hwnd] == 2 else 2222
        return 1

    def send_close(hwnd, message, wparam, lparam, flags, timeout, result):
        sent.append((hwnd, timeout))
        return 1

    def enum_windows(callback, parameter):
        for hwnd in range(100):
            if not callback(hwnd, parameter):
                return 0
        return 1

    user32 = SimpleNamespace(
        GetWindowThreadProcessId=NativeFunction(get_window_owner),
        SendMessageTimeoutW=NativeFunction(send_close),
        EnumWindows=NativeFunction(enum_windows),
    )
    monkeypatch.setattr(ctypes, "WinDLL", lambda name, use_last_error=True: kernel32 if name == "kernel32" else user32, raising=False)
    monkeypatch.setattr(managed_computer.os, "name", "nt", raising=False)

    assert managed_computer._request_windows_process_close(2222, 1234.5, timeout_ms=1000) is True
    assert len(sent) == 15
    assert None not in [hwnd for hwnd, _ in sent]
    assert len(owner_checks) == 33  # includes the final over-limit window's first owner lookup
    assert all(1 <= timeout <= 1000 for _, timeout in sent)
    assert opened == [2222] * 17
