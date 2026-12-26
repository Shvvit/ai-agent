from __future__ import annotations

import sqlite3

import pytest

from agents.run_store import AgentRunStore


def test_run_store_persists_bounded_local_metadata_and_outputs(tmp_path):
    store = AgentRunStore(tmp_path / "astra.db")
    run_id = store.start_run(
        "Zbadaj lokalny projekt",
        ("analyst", "reviewer"),
        "parallel",
        ("Analityk", "Recenzent"),
    )
    store.finish_run(run_id, ("Analiza A", "Analiza B"), "## Analityk\nAnaliza A\n\n## Recenzent\nAnaliza B")
    run = store.get_run(run_id)
    assert run["status"] == "succeeded"
    assert run["roles"] == ["analyst", "reviewer"]
    assert run["steps"][0]["status"] == "succeeded"
    assert store.list_runs()[0]["id"] == run_id
    with sqlite3.connect(tmp_path / "astra.db") as db:
        task = db.execute("SELECT task FROM agent_orchestration_runs WHERE id=?", (run_id,)).fetchone()[0]
    assert task == "Zbadaj lokalny projekt"


def test_run_store_rejects_oversized_and_invalid_runs(tmp_path):
    store = AgentRunStore(tmp_path / "astra.db")
    with pytest.raises(ValueError):
        store.start_run(" ", ("analyst",), "parallel", ("Analityk",))
    with pytest.raises(ValueError):
        store.start_run("x" * (256 * 1024 + 1), ("analyst",), "parallel", ("Analityk",))
    with pytest.raises(ValueError):
        store.start_run("task", ("analyst", "analyst"), "parallel", ("A", "B"))
    with pytest.raises(ValueError):
        store.list_runs(101)


def test_run_store_recovers_interrupted_run_for_retry(tmp_path):
    store = AgentRunStore(tmp_path / "astra.db")
    run_id = store.start_run("task", ("analyst",), "parallel", ("Analityk",))
    with sqlite3.connect(tmp_path / "astra.db") as db:
        db.execute("UPDATE agent_orchestration_runs SET lease_until=datetime('now','-1 second') WHERE id=?", (run_id,))
    recovered = store.prepare_resume(run_id)
    assert recovered["task"] == "task"
    assert recovered["roles"] == ("analyst",)
    assert store.get_run(run_id)["status"] == "running"


def test_run_store_rejects_symlink_database(tmp_path):
    target = tmp_path / "target.db"
    target.touch()
    link = tmp_path / "linked.db"
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available on this platform.")
    with pytest.raises(ValueError, match="symlink"):
        AgentRunStore(link)



def test_run_store_prevents_concurrent_resume(tmp_path):
    store = AgentRunStore(tmp_path / "astra.db")
    run_id = store.start_run("task", ("analyst",), "parallel", ("Analityk",))
    with pytest.raises(ValueError, match="still active"):
        store.prepare_resume(run_id)
