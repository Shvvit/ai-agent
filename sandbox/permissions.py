from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SandboxPermissions:
    """Explicit capability set for an isolated job; all capabilities default off."""
    read_workspace: bool = True
    write_workspace: bool = False
    network: bool = False
    subprocesses: bool = False
    host_filesystem: bool = False
    host_process_control: bool = False

    def __post_init__(self) -> None:
        for name in ("read_workspace", "write_workspace", "network", "subprocesses", "host_filesystem", "host_process_control"):
            if not isinstance(getattr(self, name), bool):
                raise ValueError(f"{name} musi być wartością bool.")

    def require(self, capability: str) -> None:
        if not isinstance(capability, str):
            raise ValueError("Nieznana możliwość sandboxa.")
        if capability not in {"read_workspace", "write_workspace", "network", "subprocesses", "host_filesystem", "host_process_control"}:
            raise ValueError("Nieznana możliwość sandboxa.")
        if not getattr(self, capability):
            raise PermissionError(f"Sandbox nie ma uprawnienia: {capability}.")
        if capability in {"host_filesystem", "host_process_control"}:
            raise PermissionError("Operacje na hoście są niedostępne dla zadań sandboxa.")
