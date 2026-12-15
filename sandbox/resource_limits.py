from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class ResourceLimits:
    """Validated resource ceilings. Enforcement must be provided by the OS sandbox."""
    cpu_seconds: int = 30
    wall_seconds: int = 60
    memory_bytes: int = 512 * 1024 * 1024
    file_bytes: int = 16 * 1024 * 1024
    process_count: int = 32
    open_files: int = 64
    output_bytes: int = 256 * 1024

    def __post_init__(self) -> None:
        bounds = {
            "cpu_seconds": (1, 3600),
            "wall_seconds": (1, 3600),
            "memory_bytes": (16 * 1024 * 1024, 8 * 1024 * 1024 * 1024),
            "file_bytes": (1024, 1024 * 1024 * 1024),
            "process_count": (1, 256),
            "open_files": (8, 4096),
            "output_bytes": (1024, 4 * 1024 * 1024),
        }
        for name, (minimum, maximum) in bounds.items():
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
                raise ValueError(f"{name} musi mieścić się w zakresie {minimum}–{maximum}.")

    @classmethod
    def from_mapping(cls, values: dict) -> "ResourceLimits":
        if not isinstance(values, dict):
            raise ValueError("Limity muszą być obiektem.")
        allowed = set(cls.__dataclass_fields__)
        if set(values) - allowed:
            raise ValueError("Nieznane ustawienie limitów zasobów.")
        return cls(**values)
