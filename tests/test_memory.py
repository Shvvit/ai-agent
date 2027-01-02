from __future__ import annotations

from contextlib import closing

import pytest

from memory.embeddings import EmbeddingsProvider
from memory.errors import EmbeddingsDisabledError, MemoryValidationError
from memory.manager import MemoryManager
from memory.retention import MemoryRetentionPolicy
from memory.short_term_memory import ShortTermMemory
from storage.workspace_store import WorkspaceStore


def _project(manager: MemoryManager, tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    return manager.create_project("Demo", root)


def test_project_memory_is_scoped_searchable_ranked_and_deletable(tmp_path):
    manager = MemoryManager(tmp_path / "astra.db")
    project = _project(manager, tmp_path)
    other = tmp_path / "other"
    other.mkdir()
    other_project = manager.create_project("Other", other)
    first = manager.remember_project(project.id, "Klient chce stronę internetową z formularzem", kind="requirement")
    manager.remember_project(project.id, "Preferowana paleta: granat i biel", kind="design")
    manager.remember_project(other_project.id, "Strona internetowa dla innego projektu", kind="note")
    results = manager.search_project(project.id, "strona internetowa formularz")
    assert results[0].id == first.id
    assert len(results) == 1
    assert manager.forget_project(project.id, first.id) is True
    assert manager.forget_project(project.id, first.id) is False
    assert manager.search_project(project.id, "formularz") == []
    assert manager.search_project(other_project.id, "formularz") == []


def test_session_memory_is_ephemeral_bounded_and_clearable():
    memory = ShortTermMemory(max_sessions=2, max_messages_per_session=2, max_message_bytes=100)
    memory.append("one", "user", "hello")
    memory.append("one", "assistant", "hi")
    memory.append("one", "user", "next")
    assert [item.content for item in memory.get("one")] == ["hi", "next"]
    memory.append("two", "user", "second")
    memory.append("three", "user", "third")
    assert memory.get("one") == []
    assert memory.stats()["sessions"] == 2
    assert memory.clear("two") is True
    assert memory.clear("two") is False


def test_memory_input_limits_and_invalid_roles_fail_closed(tmp_path):
    manager = MemoryManager(tmp_path / "astra.db")
    project = _project(manager, tmp_path)
    with pytest.raises(MemoryValidationError):
        manager.remember_project(project.id, " ")
    with pytest.raises(MemoryValidationError):
        manager.remember_project(project.id, "x", metadata={"not_json": object()})
    with pytest.raises(MemoryValidationError):
        manager.add_session_message("s", "system", "hidden system prompt")
    with pytest.raises(MemoryValidationError):
        manager.add_session_message("s", {"role": "user"}, "invalid role")
    with pytest.raises(MemoryValidationError):
        manager.search_project("", "query")
    with pytest.raises(MemoryValidationError):
        manager.add_session_message("s", "user", "x" * 20_000)


def test_missing_project_is_not_created_implicitly(tmp_path):
    store = WorkspaceStore(tmp_path / "astra.db")
    manager = MemoryManager(workspace_store=store)
    with pytest.raises(KeyError):
        manager.remember_project("missing-project", "data")


def test_memory_manager_rejects_conflicting_store_configuration(tmp_path):
    with pytest.raises(ValueError):
        MemoryManager(tmp_path / "astra.db", workspace_store=WorkspaceStore(tmp_path / "other.db"))


def test_embeddings_remain_disabled_without_local_or_remote_inference():
    with pytest.raises(EmbeddingsDisabledError):
        EmbeddingsProvider().embed(["text"])


def test_metadata_rejects_non_finite_numbers_and_oversized_values(tmp_path):
    manager = MemoryManager(tmp_path / "astra.db")
    project = _project(manager, tmp_path)
    with pytest.raises(MemoryValidationError):
        manager.remember_project(project.id, "note", metadata={"value": float("nan")})
    with pytest.raises(MemoryValidationError):
        manager.remember_project(project.id, "note", metadata={"value": "x" * 9000})


def test_memory_index_uses_local_deterministic_search(tmp_path):
    from memory.index import MemoryIndex
    from memory.long_term_memory import LongTermMemory

    store = WorkspaceStore(tmp_path / "astra.db")
    project = MemoryManager(workspace_store=store).create_project("Index", tmp_path)
    long_term = LongTermMemory(store)
    item = long_term.remember(project.id, "Wymaganie: szybka strona bez zewnętrznych skryptów")
    result = MemoryIndex(long_term).search(project.id, "szybka strona")
    assert result and result[0].id == item.id


def test_session_memory_is_not_persisted_between_manager_instances(tmp_path):
    database = tmp_path / "astra.db"
    first = MemoryManager(database)
    first.add_session_message("private-session", "user", "temporary context")
    second = MemoryManager(database)
    assert second.get_session_messages("private-session") == []


def test_short_term_memory_lru_evicts_oldest_session():
    memory = ShortTermMemory(max_sessions=2, max_messages_per_session=3)
    memory.append("a", "user", "one")
    memory.append("b", "user", "two")
    memory.get("a")
    memory.append("c", "user", "three")
    assert memory.get("a")
    assert memory.get("b") == []
    assert memory.get("c")


def test_project_memory_ttl_expires_and_is_physically_purged(tmp_path):
    import time

    manager = MemoryManager(tmp_path / "ttl.db")
    project = _project(manager, tmp_path)
    expiring = manager.remember_project(project.id, "temporary client context", ttl_seconds=1)
    permanent = manager.remember_project(project.id, "permanent project requirement")
    assert expiring.expires_at is not None
    assert permanent.expires_at is None
    assert manager.search_project(project.id, "temporary")
    time.sleep(1.05)
    assert manager.search_project(project.id, "temporary") == []
    assert manager.search_project(project.id, "permanent")[0].id == permanent.id
    assert manager.workspace.purge_expired_memory(project_id=project.id) == 0


def test_project_memory_ttl_validation_and_legacy_schema_migration(tmp_path):
    import sqlite3

    database = tmp_path / "legacy.db"
    with closing(sqlite3.connect(database)) as db, db:
        db.executescript("""
            CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT NOT NULL, root TEXT NOT NULL,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE project_memory (id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                kind TEXT NOT NULL, content TEXT NOT NULL, metadata_json TEXT NOT NULL,
                created_at TEXT NOT NULL);
        """)
    store = WorkspaceStore(database)
    with closing(sqlite3.connect(database)) as db:
        assert "expires_at" in {row[1] for row in db.execute("PRAGMA table_info(project_memory)")}
    manager = MemoryManager(workspace_store=store)
    project = _project(manager, tmp_path)
    for invalid in (True, 0, -1, 315_360_001, 1.5, "60"):
        with pytest.raises(MemoryValidationError):
            manager.remember_project(project.id, "invalid ttl", ttl_seconds=invalid)


def test_project_memory_search_treats_sql_like_metacharacters_literally(tmp_path):
    manager = MemoryManager(tmp_path / "literal-search.db")
    project = _project(manager, tmp_path)
    literal = manager.remember_project(project.id, "identifier foo_bar is literal")
    manager.remember_project(project.id, "identifier fooXbar is different")
    results = manager.search_project(project.id, "foo_bar")
    assert [item.id for item in results] == [literal.id]


def test_workspace_memory_search_rejects_invalid_direct_limits_and_scope(tmp_path):
    store = WorkspaceStore(tmp_path / "limits.db")
    for invalid in (True, 0, 201, 1.5):
        with pytest.raises(ValueError):
            store.search_memory("project", "query", limit=invalid)
    for invalid_project in ("", "  ", "x" * 65, None):
        with pytest.raises(ValueError):
            store.search_memory(invalid_project, "query")
    with pytest.raises(ValueError):
        store.search_memory("project", "x" * 257)

def test_memory_retention_policy_applies_default_and_per_kind_ttls(tmp_path):
    policy = MemoryRetentionPolicy(default_ttl_seconds=3600, ttl_by_kind={"temporary": 60, "permanent": None})
    manager = MemoryManager(tmp_path / "retention.db", retention_policy=policy)
    project = _project(manager, tmp_path)

    default_item = manager.remember_project(project.id, "default retention entry")
    temporary_item = manager.remember_project(project.id, "short-lived entry", kind="temporary")
    permanent_item = manager.remember_project(project.id, "long-lived entry", kind="permanent")
    explicit_item = manager.remember_project(project.id, "explicit override", kind="temporary", ttl_seconds=120)

    from datetime import datetime
    default_expiry = datetime.fromisoformat(default_item.expires_at)
    temporary_expiry = datetime.fromisoformat(temporary_item.expires_at)
    permanent_expiry = permanent_item.expires_at
    explicit_expiry = datetime.fromisoformat(explicit_item.expires_at)

    assert 3590 <= (default_expiry - datetime.fromisoformat(default_item.created_at)).total_seconds() <= 3610
    assert 50 <= (temporary_expiry - datetime.fromisoformat(temporary_item.created_at)).total_seconds() <= 70
    assert permanent_expiry is None
    assert 110 <= (explicit_expiry - datetime.fromisoformat(explicit_item.created_at)).total_seconds() <= 130


def test_memory_retention_policy_is_optional_and_immutable(tmp_path):
    manager = MemoryManager(tmp_path / "no-policy.db")
    project = _project(manager, tmp_path)
    item = manager.remember_project(project.id, "kept without configured retention")
    assert item.expires_at is None

    policy = MemoryRetentionPolicy(ttl_by_kind={"note": 60})
    with pytest.raises(TypeError):
        policy.ttl_by_kind["note"] = 120


def test_explicit_none_overrides_configured_memory_retention(tmp_path):
    policy = MemoryRetentionPolicy(default_ttl_seconds=3600, ttl_by_kind={"temporary": 60})
    manager = MemoryManager(tmp_path / "explicit-retention.db", retention_policy=policy)
    project = _project(manager, tmp_path)

    policy_default = manager.remember_project(project.id, "uses configured default")
    kind_default = manager.remember_project(project.id, "uses configured kind TTL", kind="temporary")
    permanent_override = manager.remember_project(
        project.id, "explicitly permanent", kind="temporary", ttl_seconds=None
    )

    assert policy_default.expires_at is not None
    assert kind_default.expires_at is not None
    assert permanent_override.expires_at is None


def test_memory_retention_policy_rejects_invalid_values():
    for invalid in (True, 0, -1, 315_360_001, 1.5, "60"):
        with pytest.raises(MemoryValidationError):
            MemoryRetentionPolicy(default_ttl_seconds=invalid)
    with pytest.raises(MemoryValidationError):
        MemoryRetentionPolicy(ttl_by_kind={" ": 60})
    with pytest.raises(MemoryValidationError):
        MemoryRetentionPolicy(ttl_by_kind={"note": float("inf")})



def test_memory_manager_lists_projects(tmp_path):
    memory = MemoryManager(tmp_path / "memory.db")
    root = tmp_path / "project"
    root.mkdir()
    project = memory.create_project("CLI project", root)

    projects = memory.list_projects()
    assert [item.id for item in projects] == [project.id]
