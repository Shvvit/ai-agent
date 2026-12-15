from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any

from storage.task_store import TaskRecord, TaskStatus, TaskStore


@dataclass(frozen=True)
class TaskSummary:
    id: str
    title: str
    status: TaskStatus
    created_at: str
    updated_at: str
    attempts: int
    error: str | None


class TaskManager:
    """Validated lifecycle facade over the persistent SQLite task store.

    The manager never executes task payloads. Workers must claim tasks and route
    them through the separately permissioned execution pipeline.
    """

    def __init__(self, store: TaskStore | None = None, *, max_title_chars: int = 20_000,
                 max_payload_bytes: int = 65_536) -> None:
        if isinstance(max_title_chars, bool) or not isinstance(max_title_chars, int) or not 1 <= max_title_chars <= 100_000:
            raise ValueError("max_title_chars musi mieścić się w zakresie 1–100000.")
        if isinstance(max_payload_bytes, bool) or not isinstance(max_payload_bytes, int) or not 1 <= max_payload_bytes <= 1_048_576:
            raise ValueError("max_payload_bytes musi mieścić się w zakresie 1 B–1 MiB.")
        self.store = store or TaskStore()
        self.max_title_chars = max_title_chars
        self.max_payload_bytes = max_payload_bytes

    def create(self, title: str, *, payload: dict[str, Any] | None = None) -> TaskRecord:
        if not isinstance(title, str):
            raise TypeError("Tytuł zadania musi być tekstem.")
        normalized = title.strip()
        if not normalized or len(normalized) > self.max_title_chars:
            raise ValueError("Tytuł zadania jest pusty lub przekracza limit długości.")
        if payload is not None and not isinstance(payload, dict):
            raise TypeError("Payload zadania musi być obiektem.")
        try:
            encoded = json.dumps(payload or {}, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Payload musi zawierać wyłącznie poprawne dane JSON.") from exc
        if len(encoded.encode("utf-8")) > self.max_payload_bytes:
            raise ValueError("Payload zadania przekracza skonfigurowany limit.")
        return self.store.create_task(normalized, payload=payload)

    def get(self, task_id: str) -> TaskRecord:
        self._validate_id(task_id)
        record = self.store.get_task(task_id)
        if record is None:
            raise KeyError(task_id)
        return record

    def list(self, *, status: TaskStatus | None = None, limit: int = 100) -> list[TaskSummary]:
        records = self.store.list_tasks(status=status, limit=limit)
        return [TaskSummary(
            id=item.id, title=item.title, status=item.status,
            created_at=item.created_at, updated_at=item.updated_at,
            attempts=item.attempts, error=item.error,
        ) for item in records]

    def claim_next(self) -> TaskRecord | None:
        return self.store.claim_next()

    def pause(self, task_id: str) -> TaskRecord:
        self._validate_existing(task_id)
        return self.store.transition(task_id, "paused")

    def resume(self, task_id: str) -> TaskRecord:
        record = self._validate_existing(task_id)
        if record.status != "paused":
            raise ValueError("Wznawiać można wyłącznie zadanie w stanie paused.")
        return self.store.transition(task_id, "queued")

    def cancel(self, task_id: str) -> TaskRecord:
        self._validate_existing(task_id)
        return self.store.transition(task_id, "cancelled")

    def retry(self, task_id: str) -> TaskRecord:
        record = self._validate_existing(task_id)
        if record.status != "failed":
            raise ValueError("Ponowić można wyłącznie zadanie zakończone błędem.")
        return self.store.transition(task_id, "queued", error=None)

    def recover_interrupted(self) -> int:
        return self.store.recover_interrupted_tasks()

    def _validate_existing(self, task_id: str) -> TaskRecord:
        self._validate_id(task_id)
        return self.get(task_id)

    @staticmethod
    def _validate_id(task_id: str) -> None:
        if not isinstance(task_id, str) or not task_id or len(task_id) > 64:
            raise ValueError("Nieprawidłowy identyfikator zadania.")
