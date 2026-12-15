from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest

from core.task_manager import TaskManager
from core.task_state import TaskState
from storage.task_store import InvalidTaskTransition, TaskStore


def manager(tmp_path, **kwargs):
    return TaskManager(TaskStore(tmp_path / "tasks.db"), **kwargs)


def test_task_manager_creates_and_lists_tasks_with_payload(tmp_path):
    tasks = manager(tmp_path)
    created = tasks.create("  Przygotuj landing page  ", payload={"kind": "website"})
    assert created.title == "Przygotuj landing page"
    assert created.status == TaskState.QUEUED
    assert created.payload == {"kind": "website"}
    listed = tasks.list(status="queued")
    assert len(listed) == 1
    assert listed[0].id == created.id


def test_task_manager_validates_titles_payload_and_bounds(tmp_path):
    tasks = manager(tmp_path, max_title_chars=10, max_payload_bytes=16)
    with pytest.raises(ValueError):
        tasks.create(" ")
    with pytest.raises(ValueError):
        tasks.create("x" * 11)
    with pytest.raises(ValueError):
        tasks.create("ok", payload={"long": "value-too-long"})
    with pytest.raises(ValueError):
        tasks.create("ok", payload={"n": float("nan")})
    with pytest.raises(TypeError):
        tasks.create("ok", payload=[])


def test_task_manager_pause_resume_cancel_lifecycle(tmp_path):
    tasks = manager(tmp_path)
    first = tasks.create("Pause")
    running = tasks.claim_next()
    assert running and running.id == first.id
    paused = tasks.pause(first.id)
    assert paused.status == "paused"
    resumed = tasks.resume(first.id)
    assert resumed.status == "queued"
    cancelled = tasks.cancel(first.id)
    assert cancelled.status == "cancelled"
    with pytest.raises(InvalidTaskTransition):
        tasks.resume(first.id)
    with pytest.raises(ValueError, match="paused"):
        tasks.resume(first.id)


def test_task_manager_retries_only_failed_tasks(tmp_path):
    tasks = manager(tmp_path)
    record = tasks.create("Retry")
    with pytest.raises(ValueError, match="wyłącznie"):
        tasks.retry(record.id)
    running = tasks.claim_next()
    assert running
    tasks.store.transition(record.id, "failed", error="test failure")
    retried = tasks.retry(record.id)
    assert retried.status == "queued"
    assert retried.error is None


def test_task_manager_claim_is_safe_under_concurrent_workers(tmp_path):
    tasks = manager(tmp_path)
    tasks.create("One job")
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: tasks.claim_next(), range(8)))
    claimed = [record for record in results if record is not None]
    assert len(claimed) == 1


def test_task_manager_missing_and_malformed_ids(tmp_path):
    tasks = manager(tmp_path)
    with pytest.raises(ValueError):
        tasks.get("")
    with pytest.raises(KeyError):
        tasks.get("missing")
    with pytest.raises(ValueError):
        tasks.cancel("x" * 100)
