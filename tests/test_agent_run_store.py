from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import sqlite3
import threading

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
    token = store.get_lease_token(run_id)
    store.finish_run(run_id, ("Analiza A", "Analiza B"), "## Analityk\nAnaliza A\n\n## Recenzent\nAnaliza B", lease_token=token)
    run = store.get_run(run_id)
    assert run["status"] == "succeeded"
    assert run["roles"] == ["analyst", "reviewer"]
    assert run["steps"][0]["status"] == "succeeded"
    assert store.list_runs()[0]["id"] == run_id
    with closing(sqlite3.connect(tmp_path / "astra.db")) as db, db:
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
    old_token = store.get_lease_token(run_id)
    with closing(sqlite3.connect(tmp_path / "astra.db")) as db, db:
        db.execute("UPDATE agent_orchestration_runs SET lease_until=datetime('now','-1 second') WHERE id=?", (run_id,))
    recovered = store.prepare_resume(run_id)
    assert recovered["lease_token"] != old_token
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


def test_run_store_checkpoints_steps_and_preserves_success_on_resume(tmp_path):
    store = AgentRunStore(tmp_path / "astra.db")
    run_id = store.start_run(
        "task", ("analyst", "reviewer"), "sequential", ("Analityk", "Recenzent")
    )
    token = store.get_lease_token(run_id)
    store.start_step(run_id, "analyst", lease_token=token)
    store.finish_step(run_id, "analyst", "Wynik zapisany", lease_token=token)
    store.start_step(run_id, "reviewer", lease_token=token)
    store.fail_run(run_id, "simulated_interruption", lease_token=token)

    with closing(sqlite3.connect(tmp_path / "astra.db")) as db, db:
        db.execute(
            "UPDATE agent_orchestration_runs SET lease_until=datetime('now','-1 second') WHERE id=?",
            (run_id,),
        )
    recovered = store.prepare_resume(run_id)
    assert recovered["steps"][0]["status"] == "succeeded"
    assert recovered["steps"][0]["output"] == "Wynik zapisany"
    assert recovered["steps"][1]["status"] == "failed"
    current = store.get_run(run_id)
    assert current["steps"][0]["status"] == "succeeded"
    assert current["steps"][1]["status"] == "queued"


def test_run_store_rejects_checkpoint_for_wrong_state_or_oversized_output(tmp_path):
    store = AgentRunStore(tmp_path / "astra.db")
    run_id = store.start_run("task", ("analyst",), "sequential", ("Analityk",))
    token = store.get_lease_token(run_id)
    with pytest.raises(ValueError, match="not active"):
        store.finish_step(run_id, "analyst", "premature", lease_token=token)
    store.start_step(run_id, "analyst", lease_token=token)
    with pytest.raises(ValueError, match="persistence limit"):
        store.finish_step(run_id, "analyst", "x" * (store.MAX_STEP_BYTES + 1), lease_token=token)
    store.finish_step(run_id, "analyst", "ok", lease_token=token)
    with pytest.raises(ValueError, match="not queued"):
        store.start_step(run_id, "analyst", lease_token=token)


def test_run_store_heartbeat_only_renews_active_runs(tmp_path):
    store = AgentRunStore(tmp_path / "astra.db")
    run_id = store.start_run("task", ("analyst",), "sequential", ("Analityk",))
    token = store.get_lease_token(run_id)
    store.heartbeat_run(run_id, lease_token=token)
    store.fail_run(run_id, "done", lease_token=token)
    with pytest.raises(ValueError, match="lease was lost"):
        store.heartbeat_run(run_id, lease_token=token)

def test_run_store_enforces_global_active_run_bound_and_releases_slots(tmp_path):
    store = AgentRunStore(tmp_path / "astra.db")
    run_ids = [
        store.start_run(f"task-{index}", ("analyst",), "sequential", ("Analityk",))
        for index in range(store.MAX_ACTIVE_RUNS)
    ]
    with pytest.raises(ValueError, match="Active orchestration run limit"):
        store.start_run("overflow", ("analyst",), "sequential", ("Analityk",))

    store.fail_run(run_ids[0], "completed_for_test", lease_token=store.get_lease_token(run_ids[0]))
    replacement = store.start_run("replacement", ("analyst",), "sequential", ("Analityk",))
    assert store.get_run(replacement)["status"] == "running"
    assert len(store.list_runs(100)) == store.MAX_ACTIVE_RUNS + 1

def test_run_store_serializes_concurrent_active_run_admission(tmp_path):
    store = AgentRunStore(tmp_path / "astra.db")
    store.MAX_ACTIVE_RUNS = 1
    barrier = threading.Barrier(2)

    def create(index):
        barrier.wait()
        try:
            return ("created", store.start_run(
                f"concurrent-{index}", ("analyst",), "sequential", ("Analityk",)
            ))
        except ValueError as exc:
            return ("rejected", str(exc))

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(create, range(2)))

    assert [status for status, _ in results].count("created") == 1
    assert [status for status, _ in results].count("rejected") == 1
    assert store.list_runs(10)[0]["status"] == "running"

def test_run_store_reclaims_expired_lease_and_resume_obeys_active_run_bound(tmp_path):
    store = AgentRunStore(tmp_path / "astra.db")
    store.MAX_ACTIVE_RUNS = 1
    expired_id = store.start_run("expired", ("analyst",), "sequential", ("Analityk",))
    store.start_step(expired_id, "analyst", lease_token=store.get_lease_token(expired_id))
    with closing(sqlite3.connect(tmp_path / "astra.db")) as db, db:
        db.execute(
            "UPDATE agent_orchestration_runs SET lease_until=datetime('now','-1 second') WHERE id=?",
            (expired_id,),
        )

    active_id = store.start_run("active", ("analyst",), "sequential", ("Analityk",))
    expired = store.get_run(expired_id)
    assert expired["status"] == "failed"
    assert expired["error_code"] == "lease_expired"
    assert expired["steps"][0]["status"] == "failed"

    with pytest.raises(ValueError, match="Active orchestration run limit"):
        store.prepare_resume(expired_id)

    store.fail_run(active_id, "finished_for_test", lease_token=store.get_lease_token(active_id))
    recovered = store.prepare_resume(expired_id)
    assert recovered["steps"][0]["status"] == "failed"
    assert store.get_run(expired_id)["steps"][0]["status"] == "queued"



def test_run_store_fences_stale_worker_after_resume(tmp_path):
    store = AgentRunStore(tmp_path / "astra.db")
    run_id = store.start_run("task", ("analyst",), "sequential", ("Analityk",))
    old_token = store.get_lease_token(run_id)
    with closing(sqlite3.connect(tmp_path / "astra.db")) as db, db:
        db.execute(
            "UPDATE agent_orchestration_runs SET lease_until=datetime('now','-1 second') WHERE id=?",
            (run_id,),
        )

    resumed = store.prepare_resume(run_id)
    new_token = resumed["lease_token"]
    assert new_token != old_token
    with pytest.raises(ValueError, match="lease was lost"):
        store.heartbeat_run(run_id, lease_token=old_token)
    with pytest.raises(ValueError, match="lease was lost"):
        store.start_step(run_id, "analyst", lease_token=old_token)
    assert store.fail_run(run_id, "stale_failure", lease_token=old_token) is False

    store.start_step(run_id, "analyst", lease_token=new_token)
    store.finish_step(run_id, "analyst", "fresh result", lease_token=new_token)
    store.finish_run(run_id, ("fresh result",), "fresh result", lease_token=new_token)
    assert store.get_run(run_id)["status"] == "succeeded"


def test_run_store_adds_fencing_token_to_existing_database(tmp_path):
    path = tmp_path / "legacy.db"
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE agent_orchestration_runs(
                id TEXT PRIMARY KEY, mode TEXT NOT NULL, status TEXT NOT NULL,
                task TEXT NOT NULL, task_sha256 TEXT NOT NULL, task_bytes INTEGER NOT NULL,
                roles_json TEXT NOT NULL, error_code TEXT, output TEXT,
                output_bytes INTEGER NOT NULL DEFAULT 0, lease_until TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE agent_orchestration_steps(
                run_id TEXT NOT NULL, ordinal INTEGER NOT NULL, agent_key TEXT NOT NULL,
                agent_name TEXT NOT NULL, status TEXT NOT NULL, output TEXT,
                output_bytes INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(run_id, ordinal)
            );
        """)
        db.execute(
            """INSERT INTO agent_orchestration_runs
               (id,mode,status,task,task_sha256,task_bytes,roles_json,lease_until)
               VALUES('legacy-run','sequential','running','task','digest',4,'["analyst"]',
                      datetime('now','+1 hour'))"""
        )

    store = AgentRunStore(path)
    token = store.get_lease_token("legacy-run")
    assert len(token) == 32


def test_run_store_connection_context_closes_database_handle(tmp_path):
    store = AgentRunStore(tmp_path / "astra.db")
    with store._connection() as db:
        assert db.execute("SELECT 1").fetchone()[0] == 1
    with pytest.raises(sqlite3.ProgrammingError, match="closed database"):
        db.execute("SELECT 1")
