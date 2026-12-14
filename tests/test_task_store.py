from __future__ import annotations

import pytest

from storage.task_store import InvalidTaskTransition, TaskStore


def test_task_is_persisted_and_can_be_reopened(tmp_path):
    database = tmp_path / "astra.db"
    store = TaskStore(database)
    task = store.create_task("Przygotuj stronę", payload={"project": "demo"})

    reopened = TaskStore(database).get_task(task.id)

    assert reopened is not None
    assert reopened.title == "Przygotuj stronę"
    assert reopened.status == "queued"
    assert reopened.payload == {"project": "demo"}


def test_task_lifecycle_and_attempt_counter(tmp_path):
    store = TaskStore(tmp_path / "astra.db")
    task = store.create_task("Test zadania")

    running = store.transition(task.id, "running")
    succeeded = store.transition(task.id, "succeeded", result={"verified": True})

    assert running.attempts == 1
    assert succeeded.status == "succeeded"
    assert succeeded.result == {"verified": True}


def test_invalid_transition_is_rejected(tmp_path):
    store = TaskStore(tmp_path / "astra.db")
    task = store.create_task("Test przejścia")

    with pytest.raises(InvalidTaskTransition):
        store.transition(task.id, "succeeded")


def test_failed_task_can_be_requeued(tmp_path):
    store = TaskStore(tmp_path / "astra.db")
    task = store.create_task("Ponów zadanie")
    store.transition(task.id, "running")
    failed = store.transition(task.id, "failed", error="API unavailable")
    queued = store.transition(task.id, "queued")

    assert failed.error == "API unavailable"
    assert queued.status == "queued"


def test_empty_title_and_invalid_limit_are_rejected(tmp_path):
    store = TaskStore(tmp_path / "astra.db")

    with pytest.raises(ValueError):
        store.create_task("   ")
    with pytest.raises(ValueError):
        store.list_tasks(limit=0)
