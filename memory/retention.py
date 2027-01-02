from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping

from memory.errors import MemoryValidationError


@dataclass(frozen=True, slots=True)
class MemoryRetentionPolicy:
    """Explicit local retention defaults; no policy is imposed unless configured.

    A per-kind value overrides default_ttl_seconds. None means keep indefinitely.
    TTL values are seconds and must be between 1 second and 10 years.
    """

    default_ttl_seconds: int | None = None
    ttl_by_kind: Mapping[str, int | None] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self._validate_ttl(self.default_ttl_seconds, "default_ttl_seconds")
        if not isinstance(self.ttl_by_kind, Mapping):
            raise MemoryValidationError("ttl_by_kind musi być mapą.")
        if len(self.ttl_by_kind) > 64:
            raise MemoryValidationError("Polityka retencji może zawierać maksymalnie 64 rodzaje pamięci.")
        normalized: dict[str, int | None] = {}
        for kind, ttl in self.ttl_by_kind.items():
            if not isinstance(kind, str) or not kind.strip() or len(kind) > 64:
                raise MemoryValidationError("Rodzaj pamięci w polityce retencji jest nieprawidłowy.")
            self._validate_ttl(ttl, f"ttl_by_kind[{kind!r}]")
            normalized[kind.strip()] = ttl
        object.__setattr__(self, "ttl_by_kind", MappingProxyType(normalized))

    @staticmethod
    def _validate_ttl(value: int | None, field_name: str) -> None:
        if value is not None and (
            isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 315_360_000
        ):
            raise MemoryValidationError(f"{field_name} musi być None albo liczbą całkowitą z zakresu 1–315360000.")

    def ttl_for(self, kind: str) -> int | None:
        if not isinstance(kind, str) or not kind.strip() or len(kind) > 64:
            raise MemoryValidationError("Rodzaj pamięci jest pusty lub zbyt długi.")
        return self.ttl_by_kind.get(kind.strip(), self.default_ttl_seconds)
