from __future__ import annotations

import json
import time

from awe.handoff import build_handoff, render_prompt
from awe.store import Store
from awe.worker import Worker


def test_add_and_claim_persists_task(tmp_path):
    store = Store(tmp_path / "state.db")
    task_id = store.add_task(".", "smoke test", ["python", "--version"])
    claimed = store.claim("test-worker")
    assert claimed is not None
    assert claimed["id"] == task_id
    assert claimed["attempts"] == 1
    assert store.list_tasks()[0]["status"] == "running"


def test_worker_executes_allowed_command(tmp_path, capsys):
    (tmp_path / "project").mkdir()
    store = Store(tmp_path / "state.db")
    store.add_task("project", "python version", ["python", "--version"])
    assert Worker(store, tmp_path).run(max_tasks=1) == 1
    task = store.list_tasks()[0]
    assert task["status"] == "succeeded"
    assert task["exit_code"] == 0
    assert "Start zadania" in capsys.readouterr().out


def test_unknown_program_is_retried_only_to_limit(tmp_path):
    (tmp_path / "project").mkdir()
    store = Store(tmp_path / "state.db")
    store.add_task("project", "blocked command", ["powershell", "-Command", "echo unsafe"], max_attempts=1)
    Worker(store, tmp_path).run(max_tasks=1)
    task = store.list_tasks()[0]
    assert task["status"] == "failed"
    assert task["attempts"] == 1


def test_project_path_cannot_escape_workspace(tmp_path):
    outside = tmp_path.parent / "outside-awe"
    outside.mkdir(exist_ok=True)
    store = Store(tmp_path / "state.db")
    store.add_task("../outside-awe", "escape attempt", ["python", "--version"], max_attempts=1)
    Worker(store, tmp_path).run(max_tasks=1)
    task = store.list_tasks()[0]
    assert task["status"] == "failed"
    assert "PermissionError" in (task["error"] or "")


def test_manual_pause_prevents_claim(tmp_path):
    store = Store(tmp_path / "state.db")
    store.add_task(".", "paused", ["python", "--version"])
    store.set_paused(True)
    assert store.claim("worker") is None


def test_expired_lease_is_recovered(tmp_path):
    store = Store(tmp_path / "state.db")
    store.add_task(".", "recover", ["python", "--version"], max_attempts=2)
    task = store.claim("dead-worker", lease_seconds=1)
    assert task is not None
    with store.connect() as db:
        db.execute("UPDATE tasks SET lease_until=? WHERE id=?", (time.time() - 10, task["id"]))
    recovered = store.claim("new-worker")
    assert recovered is not None
    assert recovered["id"] == task["id"]
    assert recovered["attempts"] == 2


def test_checkpoint_created(tmp_path):
    store = Store(tmp_path / "state.db")
    task_id = store.add_task(".", "checkpoint", ["python", "--version"])
    assert [x["phase"] for x in store.checkpoints(task_id)] == ["queued"]


def test_handoff_is_written_atomically(tmp_path):
    store = Store(tmp_path / "state.db")
    store.add_task(".", "handoff task", ["python", "--version"])
    path = build_handoff(store, tmp_path / "state" / "HANDOFF.json", tmp_path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["tasks"][0]["title"] == "handoff task"
    assert "new ChatGPT chat" in " ".join(payload["constraints"])
    assert not path.with_suffix(".json.tmp").exists()
    assert str(path) in render_prompt(path)


def test_max_attempts_is_bounded():
    import pytest
    from awe.store import Store
    with pytest.raises(ValueError):
        Store(":memory:").add_task(".", "bad", ["python"], max_attempts=11)
