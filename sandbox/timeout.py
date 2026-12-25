from __future__ import annotations

import math
import time


class ExecutionDeadline:
    """Monotonic wall-clock deadline; safe against system clock adjustments."""

    def __init__(self, seconds: float, *, clock=time.monotonic) -> None:
        if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or not math.isfinite(float(seconds)) or not 0.1 <= seconds <= 3600:
            raise ValueError("Limit czasu musi mieścić się w zakresie 0.1–3600 sekund.")
        self._clock = clock
        self._deadline = clock() + float(seconds)

    def remaining(self) -> float:
        return max(0.0, self._deadline - self._clock())

    @property
    def expired(self) -> bool:
        return self.remaining() <= 0.0

    def require_time(self) -> None:
        if self.expired:
            raise TimeoutError("Przekroczono limit czasu zadania.")
