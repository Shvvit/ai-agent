from __future__ import annotations

import sqlite3
from contextlib import closing

from automation.scheduler import PersistentScheduler
from automation.worker import SchedulerWorker
from business.pipeline import BusinessPipeline
from business.proposals import ProposalManager
from core.engine import AgentEngine
from core.verifier import Verifier
from security.audit import AuditLog
from storage.backup import create_backup, restore_backup
from storage.task_store import TaskStore
from tools.file_manager import FileManager
from tools.test_runner import TestRunner
from tools.tool_executor import ToolExecutor


class OfflineTestAgent:
    """Deterministic fake model boundary; this test must never call a network API."""

    def __init__(self, workspace):
        files = FileManager(workspace)
        self.tools = ToolExecutor(files, TestRunner(workspace=workspace))

    def run(self, prompt: str) -> str:
        if prompt.startswith("Przygotuj plan realizacji"):
            return "1. Utwórz plik. 2. Zweryfikuj jego istnienie."
        if "Wykonaj zadanie za pomocą dostępnych narzędzi." in prompt:
            self.tools.files.write_file("report.txt", "Astra offline integration OK")
            return "Zapisano plik report.txt."
        raise AssertionError("Unexpected agent prompt in deterministic integration test")


def test_offline_worker_engine_business_audit_and_backup_flow(tmp_path, monkeypatch):
    monkeypatch.setenv("AI_ENABLED", "false")
    database = tmp_path / "astra.db"
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    tasks = TaskStore(database)
    audit = AuditLog(database)
    engine = AgentEngine(
        agent=OfflineTestAgent(workspace),
        verifier=Verifier(workspace),
        task_store=tasks,
        audit=audit,
    )
    scheduler = PersistentScheduler(database)
    scheduler.add(
        "agent_task",
        60,
        {"task": "utwórz plik report.txt"},
        run_immediately=True,
    )

    worker = SchedulerWorker(scheduler, engine=engine)
    assert worker.run_once() == 1
    assert (workspace / "report.txt").read_text(encoding="utf-8") == "Astra offline integration OK"
    records = tasks.list_tasks(status="succeeded")
    assert len(records) == 1
    assert records[0].attempts == 1
    assert audit.verify() == (True, 2, None)

    business = BusinessPipeline(database, workspace=workspace)
    lead_id = business.add_lead("Example Ltd", "Website and automation", estimated_value_minor=250000)
    proposal_manager = ProposalManager(database, workspace=workspace)
    proposal_id, proposal_path = proposal_manager.create(
        lead_id,
        title="Website delivery",
        scope="Build and validate a static website",
        deliverables="Website source and handover",
        price_minor=250000,
    )
    assert proposal_manager.list(lead_id)[0]["id"] == proposal_id
    assert (workspace / proposal_path).is_file()

    product_id = business.create_product("Starter website", "Static landing page")
    assert business.advance_product(product_id) == "scoped"
    assert business.advance_product(product_id) == "building"
    artifact = business.build_static_site(
        product_id,
        headline="Astra integration",
        body="Offline product pipeline",
    )
    assert business.advance_product(product_id, qa_notes="HTML artifact exists and content is escaped") == "qa"
    assert business.advance_product(product_id, qa_notes="Manual QA evidence recorded") == "ready"
    package = business.create_delivery_package(product_id)
    import json
    import zipfile
    with zipfile.ZipFile(workspace / package) as archive:
        assert set(archive.namelist()) == {"index.html", "HANDOVER.md", "manifest.json"}
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["qa_passed"] is True
        assert manifest["artifact_sha256"]
        assert archive.read("index.html") == (workspace / artifact).read_bytes()
    assert business.advance_product(product_id, approved_delivery=True) == "delivered"
    assert (workspace / artifact).is_file()

    backup = tmp_path / "backup.db"
    restored = tmp_path / "restored.db"
    create_backup(database, backup)
    restore_backup(backup, restored)
    with closing(sqlite3.connect(restored)) as db:
        assert db.execute("SELECT COUNT(*) FROM tasks WHERE status='succeeded'").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM audit_events").fetchone()[0] == 2
        assert db.execute("SELECT COUNT(*) FROM proposals WHERE status='draft'").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM products WHERE status='delivered'").fetchone()[0] == 1
