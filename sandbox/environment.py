from __future__ import annotations

import os
from pathlib import Path


class SandboxEnvironment:
    """Builds a minimal environment instead of inheriting the host process environment."""

    _BASE_KEYS = {"PATH", "SYSTEMROOT", "WINDIR", "TMP", "TEMP"}

    def __init__(self, workspace: str | Path, *, path_value: str | None = None) -> None:
        self.workspace = Path(workspace).expanduser().resolve()
        if not self.workspace.is_dir():
            raise ValueError("Workspace sandboxa musi być istniejącym katalogiem.")
        self.path_value = path_value or ("/usr/local/bin:/usr/bin:/bin" if os.name == "posix" else os.defpath)

    def build(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        result = {
            "PATH": self.path_value,
            "PYTHONIOENCODING": "utf-8",
            "PYTHONDONTWRITEBYTECODE": "1",
            "ASTRA_WORKSPACE": str(self.workspace),
        }
        if os.name == "nt":
            for key in ("SYSTEMROOT", "WINDIR", "TMP", "TEMP"):
                value = os.environ.get(key)
                if value:
                    result[key] = value
        if extra is not None:
            if not isinstance(extra, dict):
                raise ValueError("Dodatkowe zmienne muszą być obiektem.")
            if len(extra) > 32:
                raise ValueError("Przekroczono limit dodatkowych zmiennych.")
            for key, value in extra.items():
                if not isinstance(key, str) or not key.startswith("ASTRA_JOB_") or not key[10:].replace("_", "").isalnum():
                    raise PermissionError("Dozwolone są wyłącznie zmienne ASTRA_JOB_*.")
                if not isinstance(value, str) or len(value) > 4096 or "\x00" in value:
                    raise ValueError("Nieprawidłowa wartość zmiennej środowiskowej.")
                result[key] = value
        return result
