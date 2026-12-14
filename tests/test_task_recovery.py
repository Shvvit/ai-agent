from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from storage.task_store import TaskStore


def test_claim_next_returns_oldest_queued_task_and_increments_attempts(tmp_path):
    store = TaskStore(tmp_path / "astra.db")
    first = store.create_task("Pierwsze")
    store.create_task("Drugie")

    claimed = store.claim_next()

    assert claimed is not None
    assert claimed.id == first.id
    assert claimed.status == "running"
    assert claimed.attempts == 1
    assert store.claim_next().title == "Drugie"
    assert store.claim_next() is None


def test_recovery_requeues_running_tasks_without_losing_attempts(tmp_path):
    database = tmp_path / "astra.db"
    store = TaskStore(database)
    task = store.create_task("Odzyskaj po awarii")
    store.transition(task.id, "running")

    recovered = TaskStore(database).recover_interrupted_tasks()
    record = store.get_task(task.id)

    assert recovered == 1
    assert record is not None
    assert record.status == "queued"
    assert record.attempts == 1
    assert "Recovered" in (record.error or "")


def test_concurrent_workers_never_claim_the_same_task(tmp_path):
    store = TaskStore(tmp_path / "astra.db")
    store.create_task("Jedno zadanie")

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: store.claim_next(), range(8)))

    claimed = [record for record in results if record is not None]
    assert len(claimed) == 1
