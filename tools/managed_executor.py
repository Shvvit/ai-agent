from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from tools.path_security import resolve_workspace_path


@dataclass(frozen=True)
class CommandResult:
    return_code: int
    output: str
    timed_out: bool = False


class ManagedExecutor:
    """Runs approved Python files in a Linux bubblewrap/prlimit sandbox; unsupported hosts fail closed."""

    def __init__(self, workspace: str | Path = "workspace", *,
                 approval_check: Callable[[str, str], bool] | None = None,
                 timeout_seconds: int = 30, output_limit: int = 16_384) -> None:
        if not 1 <= timeout_seconds <= 300:
            raise ValueError("timeout_seconds poza zakresem.")
        if not 256 <= output_limit <= 1_000_000:
            raise ValueError("output_limit poza zakresem.")
        self.workspace = Path(workspace).expanduser().resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.approval_check = approval_check
        self.timeout_seconds = timeout_seconds
        self.output_limit = output_limit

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
            "--", str(Path(getattr(sys, "_base_executable", sys.executable)).resolve()),
            "-I", f"/workspace/{script.relative_to(self.workspace).as_posix()}",
        ]
        return command

    def run_python(self, relative_path: str, approval_token: str) -> CommandResult:
        script = resolve_workspace_path(self.workspace, relative_path)
        if script.suffix.lower() != ".py" or not script.is_file():
            raise ValueError("Wymagany jest istniejący plik .py.")
        action = f"python:{script.relative_to(self.workspace).as_posix()}"
        if self.approval_check is None or not self.approval_check(approval_token, action):
            raise PermissionError("Brak ważnej jednorazowej zgody.")
        if not sys.platform.startswith("linux"):
            raise RuntimeError("Izolowany executor jest obecnie dostępny wyłącznie na Linux z bubblewrap/prlimit; brak niezabezpieczonego fallbacku.")
        bwrap, prlimit = shutil.which("bwrap"), shutil.which("prlimit")
        if bwrap is None or prlimit is None:
            raise RuntimeError("Wymagane są bubblewrap i prlimit; uruchomienie kodu zablokowane.")
        command = [
            prlimit, "--as=536870912", "--cpu=30", "--nproc=32",
            "--nofile=64", "--fsize=16777216", "--",
            *self._sandbox_command(bwrap, script),
        ]
        def read_limited(stream) -> str:
            stream.flush()
            size = stream.tell()
            stream.seek(max(0, size - self.output_limit))
            return stream.read().decode("utf-8", errors="replace")

        with tempfile.TemporaryFile(mode="w+b") as output_stream:
            try:
                completed = subprocess.run(
                    command, cwd=self.workspace,
                    env={"PATH": "/usr/local/bin:/usr/bin:/bin", "PYTHONIOENCODING": "utf-8"},
                    stdin=subprocess.DEVNULL, stdout=output_stream,
                    stderr=subprocess.STDOUT, timeout=self.timeout_seconds, check=False,
                )
                return CommandResult(completed.returncode, read_limited(output_stream))
            except subprocess.TimeoutExpired:
                return CommandResult(-1, read_limited(output_stream), timed_out=True)
