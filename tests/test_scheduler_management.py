from __future__ import annotations

from contextlib import closing

import sqlite3
from datetime import datetime, timezone

import pytest

from automation.scheduler import PersistentScheduler


def test_scheduler_inspects_job_without_exposing_mutable_payload_reference(tmp_path):
    scheduler = PersistentScheduler(tmp_path / "jobs.db")
    job_id = scheduler.add("csv_report", 600, {"source_path": "in.csv"})
    record = scheduler.get_job(job_id)
    assert record["id"] == job_id
    assert record["name"] == "csv_report"
    assert record["enabled"] == 1
    assert record["attempts"] == 0
    assert record["payload_json"] == '{"source_path":"in.csv"}'


@pytest.mark.parametrize("job_id", ["", "../bad", "00000000-0000-0000-0000-00000000000A"])
def test_scheduler_rejects_noncanonical_job_ids(tmp_path, job_id):
    scheduler = PersistentScheduler(tmp_path / "jobs.db")
    with pytest.raises(ValueError, match="kanonicznym UUID"):
        scheduler.get_job(job_id)
    with pytest.raises(ValueError, match="kanonicznym UUID"):
        scheduler.reschedule(job_id, 120)
    with pytest.raises(ValueError, match="kanonicznym UUID"):
        scheduler.cancel_job(job_id)

    with pytest.raises(ValueError, match="kanonicznym UUID"):
        scheduler.set_enabled(job_id, False)
    with pytest.raises(ValueError, match="kanonicznym UUID"):
        scheduler.retry_job(job_id)


def test_scheduler_reschedule_updates_interval_and_due_time_atomically(tmp_path):
    scheduler = PersistentScheduler(tmp_path / "jobs.db")
    job_id = scheduler.add("task", 600)
    updated = scheduler.reschedule(job_id, 3600)
    assert updated["interval_seconds"] == 3600
    assert datetime.fromisoformat(updated["next_run"]) > datetime.now(timezone.utc)


@pytest.mark.parametrize("interval", [True, 59, 31_536_001, 1.5, "600"])
def test_scheduler_reschedule_rejects_invalid_interval(tmp_path, interval):
    scheduler = PersistentScheduler(tmp_path / "jobs.db")
    job_id = scheduler.add("task", 600)
    with pytest.raises(ValueError):
        scheduler.reschedule(job_id, interval)


def test_scheduler_cannot_reschedule_active_or_dead_letter_job(tmp_path):
    scheduler = PersistentScheduler(tmp_path / "jobs.db")
    active_id = scheduler.add("active", 600)
    with closing(sqlite3.connect(scheduler.path)) as db, db:
        db.execute("UPDATE scheduled_jobs SET lease_token='worker-token' WHERE id=?", (active_id,))
    with pytest.raises(RuntimeError, match="aktywnie wykonywanego"):
        scheduler.reschedule(active_id, 1200)

    dead_id = scheduler.add("dead", 600)
    with closing(sqlite3.connect(scheduler.path)) as db, db:
        db.execute("UPDATE scheduled_jobs SET dead_lettered_at=? WHERE id=?",
                   (datetime.now(timezone.utc).isoformat(), dead_id))
    with pytest.raises(ValueError, match="retry_job"):
        scheduler.reschedule(dead_id, 1200)


def test_scheduler_cancel_requires_paused_unleased_job(tmp_path):
    scheduler = PersistentScheduler(tmp_path / "jobs.db")
    job_id = scheduler.add("task", 600)
    with pytest.raises(ValueError, match="Najpierw wstrzymaj"):
        scheduler.cancel_job(job_id)
    scheduler.set_enabled(job_id, False)
    scheduler.cancel_job(job_id)
    with pytest.raises(KeyError):
        scheduler.get_job(job_id)


def test_scheduler_cancel_rejects_active_lease_even_when_paused(tmp_path):
    scheduler = PersistentScheduler(tmp_path / "jobs.db")
    job_id = scheduler.add("task", 600)
    scheduler.set_enabled(job_id, False)
    with closing(sqlite3.connect(scheduler.path)) as db, db:
        db.execute("UPDATE scheduled_jobs SET lease_token='still-running' WHERE id=?", (job_id,))
    with pytest.raises(RuntimeError, match="dzierżawą"):
        scheduler.cancel_job(job_id)


def test_scheduler_get_job_reports_missing_record(tmp_path):
    scheduler = PersistentScheduler(tmp_path / "jobs.db")
    missing_id = "00000000-0000-0000-0000-000000000001"
    with pytest.raises(KeyError):
        scheduler.get_job(missing_id)
    with pytest.raises(KeyError):
        scheduler.set_enabled(missing_id, False)
    with pytest.raises(KeyError):
        scheduler.retry_job(missing_id)
