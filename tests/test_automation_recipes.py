from __future__ import annotations

from pathlib import Path

import pytest

from automation.recipes import CsvReportAutomation
from automation.scheduler import PersistentScheduler
from automation.worker import SchedulerWorker


def test_csv_report_generates_local_summary_and_group_counts(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "sales.csv").write_text(
        "region,amount\nPL,10.50\nDE,2\nPL,3.50\n",
        encoding="utf-8",
    )
    automation = CsvReportAutomation(workspace)
    relative = automation.run({
        "source_path": "sales.csv",
        "output_path": "reports/summary.md",
        "group_by": "region",
        "sum_columns": ["amount"],
    })
    report = (workspace / relative).read_text(encoding="utf-8")
    assert Path(relative).as_posix() == "reports/summary.md"
    assert "Liczba wierszy: 3" in report
    assert "amount" in report and "16.00" in report
    assert "PL: 2" in report
    assert "DE: 1" in report


def test_csv_report_runs_as_scheduler_job_without_agent_inference(tmp_path, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "input.csv").write_text("value\n1\n2\n", encoding="utf-8")
    scheduler = PersistentScheduler(tmp_path / "astra.db")
    automation = CsvReportAutomation(workspace)
    monkeypatch.setattr("automation.worker.AgentEngine", lambda: pytest.fail("CSV automation must not initialize the agent"))
    worker = SchedulerWorker(scheduler, csv_automation=automation)
    scheduler.add(
        "csv_report", 60,
        {"source_path": "input.csv", "output_path": "report.md", "sum_columns": ["value"]},
        run_immediately=True,
    )
    assert worker.run_once() == 1
    assert "3" in (workspace / "report.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("payload", [
    {"source_path": "../outside.csv", "output_path": "report.md"},
    {"source_path": "missing.csv", "output_path": "report.md"},
    {"source_path": "input.csv", "output_path": "input.csv"},
    {"source_path": "input.csv", "output_path": "report.md", "sum_columns": ["missing"]},
])
def test_csv_report_rejects_unsafe_or_invalid_paths_and_columns(tmp_path, payload):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "input.csv").write_text("value\n1\n", encoding="utf-8")
    with pytest.raises((ValueError, FileNotFoundError, PermissionError)):
        CsvReportAutomation(workspace).run(payload)


def test_csv_report_rejects_duplicate_headers_and_bad_numeric_values(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "duplicate.csv").write_text("value,value\n1,2\n", encoding="utf-8")
    automation = CsvReportAutomation(workspace)
    with pytest.raises(ValueError):
        automation.run({"source_path": "duplicate.csv", "output_path": "report.md"})
    (workspace / "bad.csv").write_text("value\nNaN\n", encoding="utf-8")
    with pytest.raises(ValueError):
        automation.run({"source_path": "bad.csv", "output_path": "report.md", "sum_columns": ["value"]})


def test_csv_report_rejects_excessively_large_numeric_exponents(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "bad.csv").write_text("value\n1e999999\n", encoding="utf-8")
    with pytest.raises(ValueError):
        CsvReportAutomation(workspace).run({
            "source_path": "bad.csv", "output_path": "report.md", "sum_columns": ["value"]
        })



def test_csv_report_rejects_rows_with_extra_fields(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "bad.csv").write_text("a,b\n1,2,3\n", encoding="utf-8")
    with pytest.raises(ValueError):
        CsvReportAutomation(workspace).run({"source_path": "bad.csv", "output_path": "report.md"})
