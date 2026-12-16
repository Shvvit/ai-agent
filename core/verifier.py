from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from business.quality import inspect_static_html
from tools.path_security import resolve_workspace_path


@dataclass
class VerificationResult:
    success: bool
    message: str


class Verifier:
    """Sprawdza rzeczywisty stan plików, a nie deklaracje modelu."""

    def __init__(self, workspace: str | Path = "workspace") -> None:
        self.workspace = Path(workspace).resolve()

    def file_exists(self, relative_path: str) -> VerificationResult:
        path = (self.workspace / relative_path).resolve()
        if not path.is_relative_to(self.workspace):
            return VerificationResult(False, "Ścieżka poza workspace jest zabroniona.")
        if not path.is_file():
            return VerificationResult(False, f"Plik nie istnieje: {relative_path}")
        return VerificationResult(True, f"Potwierdzono istnienie pliku: {relative_path}")

    def static_html(self, relative_path: str) -> VerificationResult:
        """Validate an HTML deliverable using the deterministic static quality gate."""
        try:
            path = resolve_workspace_path(self.workspace, relative_path)
            result = inspect_static_html(path)
        except (ValueError, PermissionError) as exc:
            return VerificationResult(False, f"Niebezpieczna ścieżka HTML: {exc}")
        if result.get("passed") is True:
            checks = ", ".join(str(item) for item in result.get("passed_checks", []))
            return VerificationResult(True, f"Statyczny HTML przeszedł kontrolę: {checks}")
        failures = "; ".join(str(item) for item in result.get("failures", []))
        return VerificationResult(False, f"Kontrola statycznego HTML nie przeszła: {failures or 'nieznany błąd'}")

    def file_contains(self, relative_path: str, expected_text: str) -> VerificationResult:
        result = self.file_exists(relative_path)
        if not result.success:
            return result
        actual_text = (self.workspace / relative_path).read_text(encoding="utf-8")
        if expected_text not in actual_text:
            return VerificationResult(False, "Plik nie zawiera oczekiwanego tekstu.")
        return VerificationResult(True, "Zawartość pliku została potwierdzona.")
