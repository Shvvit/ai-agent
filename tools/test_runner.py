from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

from tools.path_security import resolve_workspace_path


@dataclass
class TestResult:
    success: bool
    return_code: int
    output: str


class TestRunner:
    """Performs non-executing Python syntax validation inside the workspace."""

    __test__ = False

    def __init__(self, workspace: str | Path = "workspace", timeout: int = 30) -> None:
        if not 1 <= timeout <= 300:
            raise ValueError("timeout musi wynosić 1–300 sekund.")
        self.workspace = Path(workspace).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.timeout = timeout  # Kept for API compatibility; parsing does not spawn a process.

    def run_python(self, relative_path: str) -> TestResult:
        """Validate syntax only. Never execute untrusted source code."""
        script = resolve_workspace_path(self.workspace, relative_path)
        if not script.is_file() or script.suffix != ".py":
            raise ValueError("Podaj istniejący plik .py w workspace.")
        source = script.read_text(encoding="utf-8")
        if len(source.encode("utf-8")) > 1_000_000:
            raise ValueError("Plik przekracza limit walidacji 1 MB.")
        try:
            ast.parse(source, filename=relative_path, mode="exec")
        except SyntaxError as exc:
            location = f"linia {exc.lineno or '?'}: {exc.msg}"
            return TestResult(False, 1, f"Błąd składni Python: {location}")
        return TestResult(
            True,
            0,
            "Składnia Python jest poprawna. Kod nie został uruchomiony; wykonanie wymaga jawnej zgody i izolowanego executora.",
        )
