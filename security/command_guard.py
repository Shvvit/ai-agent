from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class GuardedCommand:
    executable: str
    arguments: tuple[str, ...]


class CommandGuard:
    """Validates argv-style commands; it never invokes a shell or starts processes."""

    _NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,63}$")
    _SHELLS = {"sh", "bash", "zsh", "fish", "cmd", "cmd.exe", "powershell", "pwsh"}
    _META = set("|;&$><`\n\r")

    def __init__(self, allowed_executables: tuple[str, ...] = ("git",), *, max_args: int = 64, max_arg_chars: int = 4096) -> None:
        if not isinstance(allowed_executables, tuple) or not allowed_executables:
            raise ValueError("Wymagana jest niepusta krotka dozwolonych programów.")
        if isinstance(max_args, bool) or not isinstance(max_args, int) or not 1 <= max_args <= 256:
            raise ValueError("Nieprawidłowy limit argumentów.")
        if isinstance(max_arg_chars, bool) or not isinstance(max_arg_chars, int) or not 1 <= max_arg_chars <= 32768:
            raise ValueError("Nieprawidłowy limit długości argumentu.")
        names = set()
        for item in allowed_executables:
            if not isinstance(item, str) or not self._NAME.fullmatch(item) or item.lower() in self._SHELLS:
                raise ValueError("Lista programów zawiera niedozwoloną nazwę.")
            names.add(item.lower())
        self.allowed = frozenset(names)
        self.max_args = max_args
        self.max_arg_chars = max_arg_chars

    def validate(self, argv: list[str] | tuple[str, ...]) -> GuardedCommand:
        if not isinstance(argv, (list, tuple)) or not argv or len(argv) - 1 > self.max_args:
            raise ValueError("Polecenie musi być niepustą listą argv o ograniczonej długości.")
        if any(not isinstance(value, str) or not value or len(value) > self.max_arg_chars or "\x00" in value for value in argv):
            raise ValueError("Argument polecenia ma nieprawidłowy typ lub rozmiar.")
        if "/" in argv[0] or "\\" in argv[0]:
            raise PermissionError("Ścieżki do plików wykonywalnych są zabronione; wymagany jest identyfikator z allowlisty.")
        executable = argv[0].lower()
        if executable not in self.allowed or executable in self._SHELLS:
            raise PermissionError("Program nie znajduje się na liście dozwolonych.")
        if any(any(char in self._META for char in value) for value in argv):
            raise PermissionError("Metaznaki powłoki są zabronione.")
        return GuardedCommand(executable, tuple(argv[1:]))
