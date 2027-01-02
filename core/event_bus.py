from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
import uuid
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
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


def _thaw(value: Any) -> Any:
    """Convert immutable event payload containers back to JSON values."""
    if isinstance(value, Mapping):
        return {key: _thaw(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw(item) for item in value]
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
    """Bounded synchronous pub/sub with optional SQLite history (not a durable queue)."""

    def __init__(
        self,
        *,
        max_subscribers: int = 128,
        history_limit: int = 256,
        max_payload_bytes: int = 65_536,
        journal_path: str | os.PathLike[str] | None = None,
    ) -> None:
        for name, value, minimum, maximum in (
            ("max_subscribers", max_subscribers, 1, 1024),
            ("history_limit", history_limit, 0, 4096),
            ("max_payload_bytes", max_payload_bytes, 128, 1_048_576),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
                raise ValueError(f"{name} musi być liczbą całkowitą z zakresu {minimum}–{maximum}.")
        if journal_path is not None and history_limit == 0:
            raise ValueError("Trwały dziennik wymaga włączonej historii zdarzeń.")
        self.max_subscribers = max_subscribers
        self.max_payload_bytes = max_payload_bytes
        self._subscriptions: dict[str, _Subscription] = {}
        self._history: deque[AstraEvent] = deque(maxlen=history_limit or None)
        self._history_enabled = history_limit > 0
        self._lock = threading.RLock()
        self._journal: sqlite3.Connection | None = None
        self._journal_path = journal_path
        if journal_path is not None:
            self._open_journal(journal_path, history_limit)

    def _open_journal(self, journal_path: str | os.PathLike[str], history_limit: int) -> None:
        raw_path = os.fspath(journal_path)
        if not isinstance(raw_path, str) or not raw_path:
            raise ValueError("Ścieżka dziennika zdarzeń musi być niepustym tekstem.")
        is_memory = raw_path == ":memory:"
        path = Path(raw_path) if not is_memory else None
        if path is not None and path.is_symlink():
            raise ValueError("Dziennik zdarzeń nie może wskazywać dowiązania symbolicznego.")
        existed = path.exists() if path is not None else True
        try:
            connection = sqlite3.connect(raw_path, timeout=1.0, isolation_level="IMMEDIATE", check_same_thread=False)
            self._journal = connection
            connection.execute("PRAGMA busy_timeout = 1000")
            connection.execute("PRAGMA synchronous = FULL")
            connection.execute(
                """CREATE TABLE IF NOT EXISTS event_journal (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    correlation_id TEXT,
                    payload_json TEXT NOT NULL
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_event_journal_name_sequence "
                "ON event_journal(name, sequence)"
            )
            columns = {row[1] for row in connection.execute("PRAGMA table_info(event_journal)")}
            required = {"sequence", "event_id", "name", "occurred_at", "correlation_id", "payload_json"}
            if not required.issubset(columns):
                raise RuntimeError("Schemat dziennika zdarzeń jest niezgodny.")
            # Check the byte length inside SQLite before materializing persisted
            # payload strings in Python. A tampered database must not be able to
            # force an unbounded allocation during journal recovery.
            oversized = connection.execute(
                "SELECT 1 FROM ("
                "SELECT payload_json FROM event_journal ORDER BY sequence DESC LIMIT ?"
                ") WHERE length(CAST(payload_json AS BLOB)) > ? LIMIT 1",
                (history_limit, self.max_payload_bytes),
            ).fetchone()
            if oversized is not None:
                raise ValueError("Payload w dzienniku przekracza skonfigurowany limit rozmiaru.")
            if path is not None and not existed and os.name == "posix":
                os.chmod(path, 0o600)
            rows = connection.execute(
                "SELECT event_id, name, occurred_at, correlation_id, payload_json "
                "FROM event_journal ORDER BY sequence DESC LIMIT ?",
                (history_limit,),
            ).fetchall()
            restored: list[AstraEvent] = []
            for event_id, name, occurred_at, correlation_id, payload_json in reversed(rows):
                payload = json.loads(payload_json)
                if not isinstance(payload, dict):
                    raise ValueError("Nieprawidłowy payload w dzienniku.")
                self._validate_event_name(name)
                restored.append(AstraEvent(
                    event_id=event_id,
                    name=name,
                    occurred_at=occurred_at,
                    correlation_id=correlation_id,
                    payload=_freeze(payload),
                ))
            self._history.extend(restored)
        except (OSError, sqlite3.Error, ValueError, TypeError, RecursionError, RuntimeError) as exc:
            if self._journal is not None:
                self._journal.close()
                self._journal = None
            raise RuntimeError("Nie można bezpiecznie otworzyć lub odczytać dziennika zdarzeń.") from exc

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

    def _persist_event(self, event: AstraEvent) -> None:
        if self._journal_path is None:
            return
        if self._journal is None:
            raise RuntimeError("Dziennik zdarzeń został zamknięty.")
        payload_json = json.dumps(_thaw(event.payload), ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        try:
            with self._journal:
                self._journal.execute(
                    "INSERT INTO event_journal(event_id, name, occurred_at, correlation_id, payload_json) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (event.event_id, event.name, event.occurred_at, event.correlation_id, payload_json),
                )
                self._journal.execute(
                    "DELETE FROM event_journal WHERE sequence NOT IN "
                    "(SELECT sequence FROM event_journal ORDER BY sequence DESC LIMIT ?)",
                    (self._history.maxlen,),
                )
        except sqlite3.Error as exc:
            raise RuntimeError("Nie udało się trwale zapisać zdarzenia; dystrybucja została wstrzymana.") from exc

    def publish(
        self,
        name: str,
        payload: Mapping[str, Any],
        *,
        correlation_id: str | None = None,
    ) -> EventDispatchResult:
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
                if self._journal_path is not None and self._journal is None:
                    raise RuntimeError("Dziennik zdarzeń został zamknięty.")
                try:
                    self._persist_event(event)
                except Exception as exc:
                    raise RuntimeError(
                        "Nie udało się trwale zapisać zdarzenia; dystrybucja została wstrzymana."
                    ) from exc
                self._history.append(event)
        failed: list[str] = []
        delivered = 0
        for subscription in subscriptions:
            try:
                subscription.handler(event)
                delivered += 1
            except Exception:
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

    def close(self) -> None:
        """Close the optional SQLite journal; safe to call more than once."""
        with self._lock:
            if self._journal is not None:
                self._journal.close()
                self._journal = None

    def __enter__(self) -> "EventBus":
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()
