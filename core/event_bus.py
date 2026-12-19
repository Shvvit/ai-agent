from __future__ import annotations

import json
import re
import threading
import uuid
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from types import MappingProxyType
from typing import Any, Callable, Mapping

from core.context import get_execution_context


EventHandler = Callable[["AstraEvent"], None]
_EVENT_NAME = re.compile(r"[a-z][a-z0-9_.-]{1,95}\Z")


def _freeze(value: Any) -> Any:
    if isinstance(value, dict):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value


@dataclass(frozen=True, slots=True)
class AstraEvent:
    event_id: str
    name: str
    occurred_at: str
    correlation_id: str | None
    payload: Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class EventDispatchResult:
    event: AstraEvent
    delivered: int
    failed_subscriber_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _Subscription:
    subscriber_id: str
    event_name: str | None
    handler: EventHandler


class EventBus:
    """Bounded, in-process synchronous event bus; not a durable queue."""

    def __init__(self, *, max_subscribers: int = 128, history_limit: int = 256,
                 max_payload_bytes: int = 65_536) -> None:
        for name, value, minimum, maximum in (
            ("max_subscribers", max_subscribers, 1, 1024),
            ("history_limit", history_limit, 0, 4096),
            ("max_payload_bytes", max_payload_bytes, 128, 1_048_576),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
                raise ValueError(f"{name} musi być liczbą całkowitą z zakresu {minimum}–{maximum}.")
        self.max_subscribers = max_subscribers
        self.max_payload_bytes = max_payload_bytes
        self._subscriptions: dict[str, _Subscription] = {}
        self._history: deque[AstraEvent] = deque(maxlen=history_limit or None)
        self._history_enabled = history_limit > 0
        self._lock = threading.RLock()

    @staticmethod
    def _validate_event_name(name: str) -> None:
        if not isinstance(name, str) or not _EVENT_NAME.fullmatch(name):
            raise ValueError("Nazwa zdarzenia musi mieć 2–96 znaków i format lowercase.dot-name.")

    def subscribe(self, handler: EventHandler, *, event_name: str | None = None) -> str:
        if not callable(handler):
            raise TypeError("Handler zdarzenia musi być callable.")
        if event_name is not None:
            self._validate_event_name(event_name)
        with self._lock:
            if len(self._subscriptions) >= self.max_subscribers:
                raise RuntimeError("Osiągnięto limit subskrybentów magistrali zdarzeń.")
            subscriber_id = uuid.uuid4().hex
            self._subscriptions[subscriber_id] = _Subscription(subscriber_id, event_name, handler)
            return subscriber_id

    def unsubscribe(self, subscriber_id: str) -> bool:
        if not isinstance(subscriber_id, str):
            raise TypeError("Identyfikator subskrypcji musi być tekstem.")
        with self._lock:
            return self._subscriptions.pop(subscriber_id, None) is not None

    def publish(self, name: str, payload: Mapping[str, Any], *,
                correlation_id: str | None = None) -> EventDispatchResult:
        self._validate_event_name(name)
        if correlation_id is None:
            context = get_execution_context()
            if context is not None:
                correlation_id = context.correlation_id
        if not isinstance(payload, Mapping) or any(not isinstance(key, str) for key in payload):
            raise ValueError("Payload zdarzenia musi być mapą z tekstowymi kluczami.")
        if correlation_id is not None and (
            not isinstance(correlation_id, str) or not correlation_id or len(correlation_id) > 128
            or any(ord(char) < 32 for char in correlation_id)
        ):
            raise ValueError("Nieprawidłowy correlation_id.")
        try:
            encoded = json.dumps(dict(payload), ensure_ascii=False, allow_nan=False,
                                 separators=(",", ":")).encode("utf-8")
        except (TypeError, ValueError, OverflowError, RecursionError) as exc:
            raise ValueError("Payload musi zawierać wyłącznie skończone, serializowalne dane JSON.") from exc
        if len(encoded) > self.max_payload_bytes:
            raise ValueError("Payload zdarzenia przekracza limit rozmiaru.")
        copied = json.loads(encoded)
        event = AstraEvent(
            event_id=uuid.uuid4().hex,
            name=name,
            occurred_at=datetime.now(timezone.utc).isoformat(),
            correlation_id=correlation_id,
            payload=_freeze(copied),
        )
        with self._lock:
            subscriptions = tuple(
                item for item in self._subscriptions.values()
                if item.event_name is None or item.event_name == name
            )
            if self._history_enabled:
                self._history.append(event)
        failed: list[str] = []
        delivered = 0
        for subscription in subscriptions:
            try:
                subscription.handler(event)
                delivered += 1
            except Exception:
                # A subscriber failure is isolated; exception text may contain secrets.
                failed.append(subscription.subscriber_id)
        return EventDispatchResult(event, delivered, tuple(failed))

    def history(self, *, event_name: str | None = None, limit: int = 100) -> tuple[AstraEvent, ...]:
        if event_name is not None:
            self._validate_event_name(event_name)
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 4096:
            raise ValueError("limit musi należeć do zakresu 1–4096.")
        with self._lock:
            events = tuple(self._history)
        if event_name is not None:
            events = tuple(event for event in events if event.name == event_name)
        return events[-limit:]
