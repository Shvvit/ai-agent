from __future__ import annotations

import os
import re
from pathlib import Path


class SandboxEnvironment:
    """Builds a minimal environment instead of inheriting the host process environment."""

    _DEFAULT_POSIX_PATH = "/usr/local/bin:/usr/bin:/bin"

    def __init__(self, workspace: str | Path, *, path_value: str | None = None) -> None:
        if not isinstance(workspace, (str, Path)):
            raise TypeError("workspace musi być ścieżką.")
        self.workspace = Path(workspace).expanduser().resolve()
        if not self.workspace.is_dir():
            raise ValueError("Workspace sandboxa musi być istniejącym katalogiem.")
        expected_path = self._DEFAULT_POSIX_PATH if os.name == "posix" else os.defpath
        if path_value is None:
            path_value = expected_path
        if (
            not isinstance(path_value, str)
            or not path_value
            or len(path_value) > 1024
            or any(char in path_value for char in ("\x00", "\r", "\n"))
        ):
            raise ValueError("Nieprawidłowa wartość PATH dla sandboxa.")
        if path_value != expected_path:
            raise PermissionError("Sandbox używa wyłącznie stałej, ograniczonej wartości PATH.")
        self.path_value = expected_path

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
                if not isinstance(key, str) or not re.fullmatch(r"ASTRA_JOB_[A-Z0-9_]{1,54}", key):
                    raise PermissionError("Dozwolone są wyłącznie zmienne ASTRA_JOB_* o ograniczonym formacie.")
                if not isinstance(value, str) or "\x00" in value or "\r" in value or "\n" in value:
                    raise ValueError("Nieprawidłowa wartość zmiennej środowiskowej.")
                try:
                    value_size = len(value.encode("utf-8"))
                except UnicodeEncodeError:
                    raise ValueError("Wartość zmiennej zawiera nieprawidłowy Unicode.") from None
                if value_size > 4096:
                    raise ValueError("Wartość zmiennej przekracza limit 4 KiB.")
                result[key] = value
        return result
