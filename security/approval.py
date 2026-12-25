from __future__ import annotations

import secrets
import threading
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class Approval:
    token: str
    action: str
    expires_at: float


class ApprovalManager:
    """In-memory, bounded, one-use approvals; restart clears all outstanding approvals."""

    def __init__(self, ttl_seconds: int = 120, *, max_pending: int = 1024) -> None:
        if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int) or not 1 <= ttl_seconds <= 900:
            raise ValueError("ttl_seconds musi mieścić się w zakresie 1–900.")
        if isinstance(max_pending, bool) or not isinstance(max_pending, int) or not 1 <= max_pending <= 100_000:
            raise ValueError("max_pending musi mieścić się w zakresie 1–100000.")
        self.ttl_seconds = ttl_seconds
        self.max_pending = max_pending
        self._items: dict[str, Approval] = {}
        self._lock = threading.Lock()

    def _purge_expired(self, now: float) -> None:
        expired = [token for token, item in self._items.items() if item.expires_at < now]
        for token in expired:
            self._items.pop(token, None)

    def issue(self, action: str) -> Approval:
        if (
            not isinstance(action, str)
            or not action.strip()
            or len(action) > 512
            or any(ord(char) < 32 or ord(char) == 127 for char in action)
        ):
            raise ValueError("Opis działania musi być tekstem 1–512 znaków bez znaków sterujących.")
        now = time.monotonic()
        with self._lock:
            self._purge_expired(now)
            if len(self._items) >= self.max_pending:
                raise RuntimeError("Limit oczekujących jednorazowych zgód został osiągnięty.")
            item = Approval(
                secrets.token_urlsafe(24),
                action.strip(),
                now + self.ttl_seconds,
            )
            self._items[item.token] = item
            return item

    def consume(self, token: str, action: str) -> bool:
        if not isinstance(token, str) or not isinstance(action, str):
            return False
        with self._lock:
            item = self._items.pop(token, None)
        return bool(
            item
            and item.expires_at >= time.monotonic()
            and secrets.compare_digest(item.action, action)
        )
