from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from tools.path_security import resolve_workspace_path
from sandbox.resource_limits import ResourceLimits


@dataclass(frozen=True)
class CommandResult:
    return_code: int
    output: str
    timed_out: bool = False


def _read_limited_output(stream, limit: int) -> str:
    """Read only the final bounded portion of a spooled process output file."""
    stream.flush()
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(max(0, size - limit), os.SEEK_SET)
    data = stream.read(limit)
    text = data.decode("utf-8", errors="replace")
    if size > limit:
        text = f"[... obcięto wcześniejsze {size - limit} bajtów ...]\n{text}"
    return text


def _kill_process_group(process: subprocess.Popen[bytes]) -> None:
    """Terminate the whole sandbox process tree, not only its direct parent."""
    if os.name == "posix":
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    else:
        # The managed executor currently runs only on Linux. Keep a safe fallback
        # for tests and future ports without claiming descendant cleanup on Windows.
        process.kill()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


class ManagedExecutor:
    """Runs approved Python files in a Linux bubblewrap/prlimit sandbox; unsupported hosts fail closed."""

    def __init__(self, workspace: str | Path = "workspace", *,
                 approval_check: Callable[[str, str], bool] | None = None,
                 timeout_seconds: int = 30, output_limit: int = 16_384,
                 resource_limits: ResourceLimits | None = None) -> None:
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int) or not 1 <= timeout_seconds <= 300:
            raise ValueError("timeout_seconds poza zakresem.")
        if isinstance(output_limit, bool) or not isinstance(output_limit, int) or not 256 <= output_limit <= 1_000_000:
            raise ValueError("output_limit poza zakresem.")
        if resource_limits is not None and not isinstance(resource_limits, ResourceLimits):
            raise TypeError("resource_limits musi być obiektem ResourceLimits.")
        if approval_check is not None and not callable(approval_check):
            raise TypeError("approval_check musi być funkcją lub None.")
        self.workspace = Path(workspace).expanduser().resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.approval_check = approval_check
        self.resource_limits = resource_limits or ResourceLimits()
        self.timeout_seconds = min(timeout_seconds, self.resource_limits.wall_seconds)
        self.output_limit = min(output_limit, self.resource_limits.output_bytes)

    def _sandbox_command(self, bwrap: str, script: Path) -> list[str]:
        command = [bwrap, "--die-with-parent", "--new-session", "--unshare-all"]
        for path in ("/usr", "/usr/local", "/bin", "/lib", "/lib64"):
            if Path(path).exists():
                command += ["--ro-bind", path, path]
        for path in ("/etc/ld.so.cache", "/etc/localtime", "/etc/ssl/certs"):
            if Path(path).exists():
                command += ["--ro-bind", path, path]
        command += [
            "--proc", "/proc", "--dev", "/dev",
            "--tmpfs", "/tmp", "--tmpfs", "/home", "--tmpfs", "/root",
            "--bind", str(self.workspace), "/workspace",
            "--chdir", "/workspace",
            "--setenv", "HOME", "/tmp",
            "--setenv", "PATH", "/usr/local/bin:/usr/bin:/bin",
            "--setenv", "PYTHONIOENCODING", "utf-8",
            "--setenv", "PYTHONDONTWRITEBYTECODE", "1",
            "--", str(Path(getattr(sys, "_base_executable", sys.executable)).resolve()),
            "-I", f"/workspace/{script.relative_to(self.workspace).as_posix()}",
        ]
        return command

    def run_python(self, relative_path: str, approval_token: str) -> CommandResult:
        if (
            not isinstance(approval_token, str)
            or not approval_token
            or len(approval_token) > 256
            or any(ord(char) < 33 or ord(char) == 127 for char in approval_token)
        ):
            raise PermissionError("Nieprawidłowy token jednorazowej zgody.")
        script = resolve_workspace_path(self.workspace, relative_path)
        if script.suffix.lower() != ".py" or not script.is_file():
            raise ValueError("Wymagany jest istniejący plik .py.")
        action = f"python:{script.relative_to(self.workspace).as_posix()}"
        if self.approval_check is None:
            raise PermissionError("Brak ważnej jednorazowej zgody.")
        try:
            approved = self.approval_check(approval_token, action)
        except Exception:
            raise PermissionError("Nie można zweryfikować jednorazowej zgody.") from None
        if approved is not True:
            raise PermissionError("Brak ważnej jednorazowej zgody.")
        if not sys.platform.startswith("linux"):
            raise RuntimeError("Izolowany executor jest obecnie dostępny wyłącznie na Linux z bubblewrap/prlimit; brak niezabezpieczonego fallbacku.")
        bwrap, prlimit = shutil.which("bwrap"), shutil.which("prlimit")
        if bwrap is None or prlimit is None:
            raise RuntimeError("Wymagane są bubblewrap i prlimit; uruchomienie kodu zablokowane.")
        limits = self.resource_limits
        command = [
            prlimit,
            f"--as={limits.memory_bytes}",
            f"--cpu={limits.cpu_seconds}",
            f"--nproc={limits.process_count}",
            f"--nofile={limits.open_files}",
            f"--fsize={limits.file_bytes}",
            "--",
            *self._sandbox_command(bwrap, script),
        ]
        with tempfile.TemporaryFile(mode="w+b") as output_stream:
            process = subprocess.Popen(
                command, cwd=self.workspace,
                env={"PATH": "/usr/local/bin:/usr/bin:/bin",
                     "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"},
                stdin=subprocess.DEVNULL, stdout=output_stream,
                stderr=subprocess.STDOUT, start_new_session=True,
            )
            try:
                return_code = process.wait(timeout=self.timeout_seconds)
                return CommandResult(return_code, _read_limited_output(output_stream, self.output_limit))
            except subprocess.TimeoutExpired:
                _kill_process_group(process)
                return CommandResult(-1, _read_limited_output(output_stream, self.output_limit), timed_out=True)
