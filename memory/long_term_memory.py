from __future__ import annotations

import json
from storage.workspace_store import MemoryItem, WorkspaceStore
from memory.errors import MemoryValidationError
from memory.retrieval import rank_memory_items, tokenize


class LongTermMemory:
    """Explicit project-scoped memory backed by Astra's local SQLite store."""

    def __init__(self, store: WorkspaceStore, *, max_content_bytes: int = 32_768) -> None:
        if isinstance(max_content_bytes, bool) or not isinstance(max_content_bytes, int) or not 1 <= max_content_bytes <= 1_048_576:
            raise ValueError("max_content_bytes musi mieścić się w zakresie 1 B–1 MiB.")
        self.store = store
        self.max_content_bytes = max_content_bytes

    def remember(self, project_id: str, content: str, *, kind: str = "note",
                 metadata: dict[str, object] | None = None,
                 ttl_seconds: int | None = None) -> MemoryItem:
        if not isinstance(project_id, str) or not project_id.strip() or len(project_id) > 64:
            raise MemoryValidationError("Nieprawidłowy identyfikator projektu.")
        if not isinstance(content, str) or not content.strip():
            raise MemoryValidationError("Treść pamięci nie może być pusta.")
        normalized = content.strip()
        if len(normalized.encode("utf-8")) > self.max_content_bytes:
            raise MemoryValidationError("Treść pamięci przekracza skonfigurowany limit.")
        if not isinstance(kind, str) or not kind.strip() or len(kind) > 64:
            raise MemoryValidationError("Rodzaj pamięci jest pusty lub zbyt długi.")
        if ttl_seconds is not None and (
            isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int)
            or not 1 <= ttl_seconds <= 315_360_000
        ):
            raise MemoryValidationError("ttl_seconds musi należeć do zakresu 1–315360000 albo być None.")
        if metadata is not None and not isinstance(metadata, dict):
            raise MemoryValidationError("Metadane pamięci muszą być obiektem JSON.")
        try:
            encoded = json.dumps(metadata or {}, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        except (TypeError, ValueError, OverflowError) as exc:
            raise MemoryValidationError("Metadane muszą być poprawnym JSON-em.") from exc
        if len(encoded.encode("utf-8")) > 8_192:
            raise MemoryValidationError("Metadane przekraczają limit 8 KiB.")
        return self.store.remember(project_id, normalized, kind=kind.strip(), metadata=metadata or {}, ttl_seconds=ttl_seconds)

    def search(self, project_id: str, query: str, *, limit: int = 20) -> list[MemoryItem]:
        if not isinstance(project_id, str) or not project_id.strip() or len(project_id) > 64:
            raise MemoryValidationError("Nieprawidłowy identyfikator projektu.")
        if not isinstance(query, str) or not query.strip() or len(query) > 256:
            raise MemoryValidationError("Zapytanie jest puste lub przekracza 256 znaków.")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit musi mieścić się w zakresie 1–100.")
        tokens = tokenize(query)
        if not tokens:
            return []
        candidates: dict[str, MemoryItem] = {}
        for token in tokens:
            for item in self.store.search_memory(project_id, token, limit=200):
                candidates[item.id] = item
        if len(tokens) > 1:
            for item in self.store.search_memory(project_id, query.strip(), limit=200):
                candidates[item.id] = item
        return rank_memory_items(query, list(candidates.values()))[:limit]

    def forget(self, project_id: str, memory_id: str) -> bool:
        if not isinstance(project_id, str) or not project_id.strip() or len(project_id) > 64:
            raise MemoryValidationError("Nieprawidłowy identyfikator projektu.")
        if not isinstance(memory_id, str) or not memory_id.strip() or len(memory_id) > 64:
            raise MemoryValidationError("Nieprawidłowy identyfikator wpisu pamięci.")
        return self.store.delete_memory(memory_id, project_id=project_id)
