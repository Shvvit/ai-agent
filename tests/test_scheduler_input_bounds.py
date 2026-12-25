from __future__ import annotations

import math

import pytest

from automation.scheduler import PersistentScheduler


def test_scheduler_accepts_bounded_json_payload(tmp_path):
    scheduler = PersistentScheduler(tmp_path / "astra.db")
    job_id = scheduler.add("daily-task", 60, {"task": "hello", "count": 2})
    jobs = scheduler.list()
    assert len(jobs) == 1
    assert jobs[0]["id"] == job_id
    assert jobs[0]["payload_json"] == '{"task":"hello","count":2}'


@pytest.mark.parametrize("interval", [True, False, 59, 31_536_001, 60.5, "60"])
def test_scheduler_rejects_invalid_interval_types_and_bounds(tmp_path, interval):
    scheduler = PersistentScheduler(tmp_path / "astra.db")
    with pytest.raises(ValueError):
        scheduler.add("job", interval)


def test_scheduler_rejects_unbounded_job_names(tmp_path):
    scheduler = PersistentScheduler(tmp_path / "astra.db")
    with pytest.raises(ValueError, match="1–120"):
        scheduler.add("x" * 121, 60)


@pytest.mark.parametrize("payload", [
    {"data": "x" * 65_537},
    {"value": math.nan},
    {"value": math.inf},
])
def test_scheduler_rejects_oversized_or_non_finite_payloads(tmp_path, payload):
    scheduler = PersistentScheduler(tmp_path / "astra.db")
    with pytest.raises(ValueError):
        scheduler.add("job", 60, payload)


def test_scheduler_rejects_non_object_payload(tmp_path):
    scheduler = PersistentScheduler(tmp_path / "astra.db")
    with pytest.raises(ValueError):
        scheduler.add("job", 60, ["not", "an", "object"])


@pytest.mark.parametrize("limit", [True, False, 0, 101, 1.5, "10"])
def test_scheduler_rejects_invalid_run_due_limits(tmp_path, limit):
    scheduler = PersistentScheduler(tmp_path / "astra.db")
    with pytest.raises(ValueError):
        scheduler.run_due({}, limit=limit)


def test_scheduler_rejects_non_mapping_handlers(tmp_path):
    scheduler = PersistentScheduler(tmp_path / "astra.db")
    with pytest.raises(ValueError):
        scheduler.run_due([], limit=1)
