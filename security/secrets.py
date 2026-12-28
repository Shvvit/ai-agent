from __future__ import annotations

import os
import re
from collections.abc import Iterable


_NAME = re.compile(r"^[A-Z][A-Z0-9_]{0,127}$")


class EnvironmentSecretProvider:
    """Read-only secret source backed by process environment; never persists secrets."""

    def __init__(self, environ=None) -> None:
        self._environ = os.environ if environ is None else environ

    def get(self, name: str) -> str | None:
        if not isinstance(name, str) or not _NAME.fullmatch(name):
            raise ValueError("Nieprawidłowa nazwa sekretu.")
        value = self._environ.get(name)
        if value is None:
            return None
        if not isinstance(value, str) or len(value) > 4096 or any(ord(char) < 33 for char in value):
            raise ValueError("Sekret ma nieprawidłowy format.")
        return value

    def get_first(self, names: Iterable[str]) -> str | None:
        if isinstance(names, (str, bytes)):
            raise ValueError("Lista nazw sekretów musi być iterowalna.")
        for name in names:
            value = self.get(name)
            if value:
                return value
        return None

    @staticmethod
    def redact(value: str, secrets: Iterable[str]) -> str:
        if not isinstance(value, str):
            raise TypeError("Tekst do redakcji musi być tekstem.")
        if isinstance(secrets, (str, bytes)):
            raise ValueError("Sekrety do redakcji muszą być iterowalną kolekcją wartości.")
        candidates = set()
        for secret in secrets:
            if isinstance(secret, str) and len(secret) >= 4:
                candidates.add(secret)
        # Replace longest values first so overlapping credentials do not leave
        # recognizable suffixes behind (e.g. "abcd" before "abcdefgh").
        result = value
        for secret in sorted(candidates, key=lambda item: (-len(item), item)):
            result = result.replace(secret, "[REDACTED]")
        return result
