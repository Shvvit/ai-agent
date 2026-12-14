from __future__ import annotations

import os
import subprocess
import sys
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
    """Runs only a Python file inside workspace, after a one-shot approval."""

    def __init__(
        self, workspace: str | Path = "workspace", *,
        approval_check: Callable[[str, str], bool] | None = None,
        timeout_seconds: int = 30, output_limit: int = 16_384,
    ) -> None:
        if not 1 <= timeout_seconds <= 300:
            raise ValueError("timeout_seconds musi mieścić się w zakresie 1–300.")
        if not 256 <= output_limit <= 1_000_000:
            raise ValueError("output_limit poza dozwolonym zakresem.")
        self.workspace = Path(workspace).expanduser().resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.approval_check = approval_check
        self.timeout_seconds = timeout_seconds
        self.output_limit = output_limit

    def run_python(self, relative_path: str, approval_token: str) -> CommandResult:
        script = resolve_workspace_path(self.workspace, relative_path)
        if script.suffix.lower() != ".py" or not script.is_file():
            raise ValueError("Do uruchomienia wymagany jest istniejący plik .py.")
        action = f"python:{script.relative_to(self.workspace).as_posix()}"
        if self.approval_check is None or not self.approval_check(approval_token, action):
            raise PermissionError("Brak ważnej, jednorazowej zgody na uruchomienie.")
        env = {"PATH": os.environ.get("PATH", ""), "PYTHONIOENCODING": "utf-8"}
        try:
            completed = subprocess.run(
                [sys.executable, "-I", str(script)],
                cwd=self.workspace, env=env, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
                timeout=self.timeout_seconds, check=False,
            )
            return CommandResult(completed.returncode, completed.stdout[-self.output_limit:])
        except subprocess.TimeoutExpired as exc:
            output = exc.stdout or ""
            if isinstance(output, bytes):
                output = output.decode("utf-8", errors="replace")
            return CommandResult(-1, str(output)[-self.output_limit:], timed_out=True)
