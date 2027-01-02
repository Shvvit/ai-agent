from __future__ import annotations

from pathlib import Path

from core.paths import get_db_path
from memory.long_term_memory import LongTermMemory
from memory.retention import MemoryRetentionPolicy
from memory.short_term_memory import SessionMessage, ShortTermMemory
from storage.workspace_store import MemoryItem, Project, WorkspaceStore


class _UseRetentionPolicy:
    __slots__ = ()


_USE_RETENTION_POLICY = _UseRetentionPolicy()


class MemoryManager:
    """Explicit facade for ephemeral sessions and persistent project memory.

    Session messages are process-local. Project memories are persisted locally
    in the existing Astra SQLite database and are never sent to a model/provider.
    No conversation is stored automatically.
    """

    def __init__(self, database_path: str | Path | None = None, *,
                 workspace_store: WorkspaceStore | None = None,
                 short_term: ShortTermMemory | None = None,
                 retention_policy: MemoryRetentionPolicy | None = None) -> None:
        if workspace_store is not None and not isinstance(workspace_store, WorkspaceStore):
            raise TypeError("workspace_store musi być instancją WorkspaceStore.")
        if short_term is not None and not isinstance(short_term, ShortTermMemory):
            raise TypeError("short_term musi być instancją ShortTermMemory.")
        if retention_policy is not None and not isinstance(retention_policy, MemoryRetentionPolicy):
            raise TypeError("retention_policy musi być instancją MemoryRetentionPolicy.")
        if workspace_store is not None and database_path is not None:
            raise ValueError("Podaj workspace_store albo database_path, nie oba jednocześnie.")
        self.workspace = workspace_store or WorkspaceStore(database_path or get_db_path("astra.db"))
        self.project = LongTermMemory(self.workspace)
        self.session = short_term or ShortTermMemory()
        self.retention_policy = retention_policy

    def create_project(self, name: str, root: str | Path) -> Project:
        return self.workspace.create_project(name, root)

    def list_projects(self, *, limit: int = 100) -> list[Project]:
        return self.workspace.list_projects(limit=limit)

    def remember_project(self, project_id: str, content: str, *, kind: str = "note",
                         metadata: dict[str, object] | None = None,
                         ttl_seconds: int | None | _UseRetentionPolicy = _USE_RETENTION_POLICY) -> MemoryItem:
        if ttl_seconds is _USE_RETENTION_POLICY:
            effective_ttl = self.retention_policy.ttl_for(kind) if self.retention_policy is not None else None
        else:
            effective_ttl = ttl_seconds
        return self.project.remember(project_id, content, kind=kind, metadata=metadata, ttl_seconds=effective_ttl)

    def search_project(self, project_id: str, query: str, *, limit: int = 20) -> list[MemoryItem]:
        return self.project.search(project_id, query, limit=limit)

    def forget_project(self, project_id: str, memory_id: str) -> bool:
        return self.project.forget(project_id, memory_id)

    def purge_expired_memory(self, *, project_id: str | None = None) -> int:
        """Physically delete expired project memories from the local SQLite store."""
        return self.workspace.purge_expired_memory(project_id=project_id)

    def add_session_message(self, session_id: str, role: str, content: str) -> SessionMessage:
        return self.session.append(session_id, role, content)

    def get_session_messages(self, session_id: str, *, limit: int | None = None) -> list[SessionMessage]:
        return self.session.get(session_id, limit=limit)

    def clear_session(self, session_id: str) -> bool:
        return self.session.clear(session_id)
