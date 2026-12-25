from __future__ import annotations

from memory.long_term_memory import LongTermMemory
from storage.workspace_store import MemoryItem


class MemoryIndex:
    """Deterministic local project-memory search facade."""

    def __init__(self, memory: LongTermMemory) -> None:
        self.memory = memory

    def search(self, project_id: str, query: str, *, limit: int = 20) -> list[MemoryItem]:
        return self.memory.search(project_id, query, limit=limit)
