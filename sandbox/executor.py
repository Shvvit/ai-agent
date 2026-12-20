from __future__ import annotations

from pathlib import Path
from typing import Callable

from sandbox.permissions import SandboxPermissions
from sandbox.resource_limits import ResourceLimits
from tools.managed_executor import CommandResult, ManagedExecutor


class SandboxExecutor:
    """Least-privilege facade over the Linux bubblewrap/prlimit managed executor.

    No shell fallback or unsandboxed execution is provided on unsupported hosts.
    """

    def __init__(
        self,
        workspace: str | Path,
        *,
        permissions: SandboxPermissions | None = None,
        approval_check: Callable[[str, str], bool] | None = None,
        resource_limits: ResourceLimits | None = None,
        timeout_seconds: int = 30,
        output_limit: int = 16_384,
    ) -> None:
        if permissions is not None and not isinstance(permissions, SandboxPermissions):
            raise TypeError("permissions musi być obiektem SandboxPermissions.")
        if approval_check is not None and not callable(approval_check):
            raise TypeError("approval_check musi być funkcją lub None.")
        self.permissions = permissions or SandboxPermissions()
        if self.permissions.network:
            raise PermissionError("Sieć nie jest obsługiwana przez executor; pozostaje zablokowana.")
        if self.permissions.host_filesystem or self.permissions.host_process_control:
            raise PermissionError("Sandbox nie może otrzymać uprawnień do systemu hosta.")
        self._executor = ManagedExecutor(
            workspace,
            approval_check=approval_check,
            resource_limits=resource_limits,
            timeout_seconds=timeout_seconds,
            output_limit=output_limit,
        )

    def run_python(self, relative_path: str, approval_token: str) -> CommandResult:
        self.permissions.require("read_workspace")
        self.permissions.require("subprocesses")
        self.permissions.require("write_workspace")
        return self._executor.run_python(relative_path, approval_token)


__all__ = ["SandboxExecutor", "CommandResult"]
