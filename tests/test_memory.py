from __future__ import annotations

import pytest

from memory.embeddings import EmbeddingsProvider
from memory.errors import EmbeddingsDisabledError, MemoryValidationError
from memory.manager import MemoryManager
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
