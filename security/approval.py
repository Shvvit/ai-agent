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
    """In-memory, one-use approvals; restart clears all outstanding approvals."""

    def __init__(self, ttl_seconds: int = 120) -> None:
        if not 1 <= ttl_seconds <= 900:
            raise ValueError("ttl_seconds musi mieścić się w zakresie 1–900.")
        self.ttl_seconds = ttl_seconds
        self._items: dict[str, Approval] = {}
        self._lock = threading.Lock()

    def issue(self, action: str) -> Approval:
        if not isinstance(action, str) or not action.strip():
            raise ValueError("Opis działania nie może być pusty.")
        item = Approval(secrets.token_urlsafe(24), action.strip(), time.monotonic() + self.ttl_seconds)
        with self._lock:
            self._items[item.token] = item
        return item

    def consume(self, token: str, action: str) -> bool:
        if not isinstance(token, str) or not isinstance(action, str):
            return False
        with self._lock:
            item = self._items.pop(token, None)
        return bool(item and item.expires_at >= time.monotonic() and secrets.compare_digest(item.action, action))
