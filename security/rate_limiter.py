from __future__ import annotations

import math
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True, slots=True)
class RateLimitDecision:
    allowed: bool
    limit: int
    remaining: int
    retry_after_seconds: float


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window limiter with a hard key cap.

    Keys are not logged or persisted. When the key cap is reached, new keys are
    rejected rather than evicting active buckets and weakening the limit.
    """

    def __init__(self, limit: int = 60, window_seconds: float = 60.0, *,
                 max_keys: int = 10_000, clock: Callable[[], float] = time.monotonic) -> None:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100_000:
            raise ValueError("limit musi należeć do zakresu 1–100000.")
        if isinstance(window_seconds, bool) or not isinstance(window_seconds, (int, float)) or not 0.01 <= window_seconds <= 86_400:
            raise ValueError("window_seconds musi należeć do zakresu 0.01–86400.")
        if isinstance(max_keys, bool) or not isinstance(max_keys, int) or not 1 <= max_keys <= 1_000_000:
            raise ValueError("max_keys musi należeć do zakresu 1–1000000.")
        if not callable(clock):
            raise TypeError("clock musi być callable.")
        self.limit = limit
        self.window_seconds = float(window_seconds)
        self.max_keys = max_keys
        self._clock = clock
        self._events: dict[str, deque[float]] = {}
        # A full key table must not trigger an O(max_keys) purge for every
        # attacker-controlled new key. Global cleanup is throttled; admission
        # remains fail-closed during the short cleanup interval.
        self._next_global_purge_at = 0.0
        self._global_purge_interval = min(1.0, self.window_seconds)
        self._lock = threading.Lock()

    def _purge_key(self, key: str, now: float) -> deque[float] | None:
        events = self._events.get(key)
        if events is None:
            return None
        cutoff = now - self.window_seconds
        while events and events[0] <= cutoff:
            events.popleft()
        if not events:
            self._events.pop(key, None)
            return None
        return events

    def _purge(self, now: float) -> None:
        for key in tuple(self._events):
            self._purge_key(key, now)

    def _now(self) -> float:
        try:
            raw_value = self._clock()
            if isinstance(raw_value, bool) or not isinstance(raw_value, (int, float)):
                raise TypeError("invalid clock value")
            value = float(raw_value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise RuntimeError("Zegar monotoniczny zwrócił nieprawidłową wartość.") from exc
        if not math.isfinite(value) or value < 0:
            raise RuntimeError("Zegar monotoniczny zwrócił nieprawidłową wartość.")
        return value

    def allow(self, key: str, *, cost: int = 1) -> RateLimitDecision:
        if not isinstance(key, str) or not key or len(key) > 256 or any(ord(char) < 32 for char in key):
            raise ValueError("Klucz limitu musi mieć 1–256 znaków bez znaków sterujących.")
        if isinstance(cost, bool) or not isinstance(cost, int) or not 1 <= cost <= self.limit:
            raise ValueError("cost musi być dodatnią liczbą całkowitą nie większą niż limit.")
        now = self._now()
        with self._lock:
            events = self._purge_key(key, now)
            if events is None:
                if len(self._events) >= self.max_keys:
                    if now >= self._next_global_purge_at:
                        self._purge(now)
                        self._next_global_purge_at = now + self._global_purge_interval
                    if len(self._events) >= self.max_keys:
                        return RateLimitDecision(False, self.limit, 0, self.window_seconds)
                events = deque()
                self._events[key] = events
            used = len(events)
            if used + cost > self.limit:
                retry = max(0.0, self.window_seconds - (now - events[0]))
                return RateLimitDecision(False, self.limit, max(0, self.limit - used), retry)
            events.extend([now] * cost)
            return RateLimitDecision(True, self.limit, self.limit - used - cost, 0.0)

    def clear(self, key: str) -> bool:
        if not isinstance(key, str):
            raise TypeError("Klucz limitu musi być tekstem.")
        with self._lock:
            return self._events.pop(key, None) is not None

    def active_keys(self) -> int:
        now = self._now()
        with self._lock:
            self._purge(now)
            return len(self._events)
