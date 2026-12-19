from __future__ import annotations

from collections import OrderedDict, deque
from dataclasses import dataclass
from datetime import datetime, timezone
import threading

from memory.errors import MemoryValidationError


@dataclass(frozen=True, slots=True)
class SessionMessage:
    session_id: str
    role: str
    content: str
    created_at: str


class ShortTermMemory:
    """Bounded process-local conversation context; never writes to disk."""

    def __init__(self, *, max_sessions: int = 100, max_messages_per_session: int = 40, max_message_bytes: int = 16_384) -> None:
        for name, value, minimum, maximum in (
            ("max_sessions", max_sessions, 1, 10_000),
            ("max_messages_per_session", max_messages_per_session, 1, 500),
            ("max_message_bytes", max_message_bytes, 1, 1_048_576),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
                raise ValueError(f"{name} musi mieścić się w zakresie {minimum}–{maximum}.")
        self.max_sessions = max_sessions
        self.max_messages_per_session = max_messages_per_session
        self.max_message_bytes = max_message_bytes
        self._sessions: OrderedDict[str, deque[SessionMessage]] = OrderedDict()
        self._lock = threading.RLock()

    @staticmethod
    def _validate_session_id(session_id: str) -> str:
        if not isinstance(session_id, str) or not session_id.strip() or len(session_id) > 128:
            raise MemoryValidationError("Identyfikator sesji jest pusty lub przekracza 128 znaków.")
        return session_id.strip()

    def append(self, session_id: str, role: str, content: str) -> SessionMessage:
        identifier = self._validate_session_id(session_id)
        if not isinstance(role, str) or role not in {"user", "assistant"}:
            raise MemoryValidationError("Pamięć sesji przyjmuje wyłącznie role user i assistant.")
        if not isinstance(content, str) or not content.strip():
            raise MemoryValidationError("Treść wiadomości nie może być pusta.")
        normalized = content.strip()
        if len(normalized.encode("utf-8")) > self.max_message_bytes:
            raise MemoryValidationError("Wiadomość przekracza limit pamięci krótkoterminowej.")
        item = SessionMessage(identifier, role, normalized, datetime.now(timezone.utc).isoformat())
        with self._lock:
            messages = self._sessions.get(identifier)
            if messages is None:
                messages = deque(maxlen=self.max_messages_per_session)
                self._sessions[identifier] = messages
            else:
                self._sessions.move_to_end(identifier)
            messages.append(item)
            while len(self._sessions) > self.max_sessions:
                self._sessions.popitem(last=False)
        return item

    def get(self, session_id: str, *, limit: int | None = None) -> list[SessionMessage]:
        identifier = self._validate_session_id(session_id)
        if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= self.max_messages_per_session):
            raise ValueError("limit przekracza skonfigurowany zakres pamięci sesji.")
        with self._lock:
            messages = self._sessions.get(identifier)
            if messages is None:
                return []
            self._sessions.move_to_end(identifier)
            result = list(messages)
        return result[-limit:] if limit is not None else result

    def clear(self, session_id: str) -> bool:
        identifier = self._validate_session_id(session_id)
        with self._lock:
            return self._sessions.pop(identifier, None) is not None

    def clear_all(self) -> int:
        with self._lock:
            count = len(self._sessions)
            self._sessions.clear()
        return count

    def stats(self) -> dict[str, int]:
        with self._lock:
            return {"sessions": len(self._sessions), "messages": sum(len(items) for items in self._sessions.values()),
                    "max_sessions": self.max_sessions, "max_messages_per_session": self.max_messages_per_session}
