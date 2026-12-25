from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

import psutil


@dataclass(frozen=True)
class HealthSnapshot:
    cpu_percent: float
    memory_total_bytes: int
    memory_available_bytes: int
    memory_percent: float
    disk_total_bytes: int
    disk_free_bytes: int
    disk_percent: float

    def to_dict(self) -> dict[str, int | float]:
        return asdict(self)


def collect_health(path: str | Path = ".") -> HealthSnapshot:
    """Collect a lightweight local resource snapshot without network access."""
    target = Path(path).expanduser().resolve()
    target.mkdir(parents=True, exist_ok=True)
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage(str(target))
    return HealthSnapshot(
        cpu_percent=psutil.cpu_percent(interval=None),
        memory_total_bytes=memory.total,
        memory_available_bytes=memory.available,
        memory_percent=memory.percent,
        disk_total_bytes=disk.total,
        disk_free_bytes=disk.free,
        disk_percent=disk.percent,
    )
