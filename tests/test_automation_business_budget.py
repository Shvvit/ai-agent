from contextlib import closing
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
import pytest

from models.budget import BudgetExceededError, BudgetLedger
from models.client import ModelDisabledError, RemoteModelClient
from automation.scheduler import PersistentScheduler
from business.pipeline import BusinessPipeline


def test_budget_ledger_reserves_and_enforces_monthly_cap(tmp_path):
    ledger = BudgetLedger(tmp_path / "budget.db", monthly_limit_pln="2")
    reservation = ledger.reserve(Decimal("1.50"))
    with pytest.raises(BudgetExceededError):
        ledger.reserve(Decimal("0.51"))
    ledger.settle(reservation, Decimal("1.25"))
    assert ledger.status()["committed_pln"] == "1.25"
    with pytest.raises(ValueError):
        ledger.settle(reservation)


def test_budget_records_actual_cost_even_when_estimate_was_too_low(tmp_path):
    ledger = BudgetLedger(tmp_path / "budget.db", monthly_limit_pln="2")
    reservation = ledger.reserve(Decimal("1"))
    ledger.settle(reservation, Decimal("3"))
    assert ledger.status()["committed_pln"] == "3"
    with pytest.raises(BudgetExceededError):
        ledger.reserve(Decimal("0.01"))


def test_budget_reservations_are_serialized_across_instances(tmp_path):
    database = tmp_path / "shared.db"
    ledgers = [BudgetLedger(database, monthly_limit_pln="1") for _ in range(8)]
    def reserve(ledger):
        try:
            ledger.reserve(Decimal("0.20"))
            return True
        except BudgetExceededError:
            return False
    with ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = list(pool.map(reserve, ledgers))
    assert sum(outcomes) == 5


def test_unsettled_budget_reservation_survives_restart(tmp_path):
    database = tmp_path / "persistent.db"
    BudgetLedger(database, monthly_limit_pln="1").reserve(Decimal("0.75"))
    reopened = BudgetLedger(database, monthly_limit_pln="1")
    with pytest.raises(BudgetExceededError):
        reopened.reserve(Decimal("0.30"))


def test_remote_model_is_disabled_by_default(monkeypatch, tmp_path):
    monkeypatch.setenv("AI_ENABLED", "false")
    client = RemoteModelClient(ledger=BudgetLedger(tmp_path / "budget.db"))
    with pytest.raises(ModelDisabledError):
        client.generate([{"role": "user", "content": "hello"}])


def test_scheduler_persists_and_runs_due_handler(tmp_path):
    scheduler = PersistentScheduler(tmp_path / "scheduler.db")
    job_id = scheduler.add("test_handler", 60, {"value": 7}, run_immediately=True)
    observed = []
    assert scheduler.run_due({"test_handler": lambda payload: observed.append(payload["value"])}) == 1
    assert observed == [7]
    assert scheduler.list()[0]["id"] == job_id
    assert scheduler.run_due({"test_handler": lambda payload: observed.append(payload["value"])}) == 0


def test_scheduler_records_handler_failure(tmp_path):
    scheduler = PersistentScheduler(tmp_path / "scheduler.db")
    scheduler.add("broken", 60, run_immediately=True)
    assert scheduler.run_due({"broken": lambda _: (_ for _ in ()).throw(RuntimeError("boom"))}) == 0
    assert "RuntimeError" in scheduler.list()[0]["last_error"]


def test_product_delivery_requires_qa_artifact_and_explicit_approval(tmp_path):
    workspace = tmp_path / "workspace"
    pipeline = BusinessPipeline(tmp_path / "business.db", workspace=workspace)
    product = pipeline.create_product("Landing page", "A simple landing page")
    assert pipeline.advance_product(product) == "scoped"
    assert pipeline.advance_product(product) == "building"
    artifact = pipeline.build_static_site(product, headline="<Landing>", body="A & B")
    assert "&lt;Landing&gt;" in (workspace / artifact).read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="kontroli jakości"):
        pipeline.advance_product(product)
    assert pipeline.advance_product(product, qa_notes="Automated checks passed") == "qa"
    assert pipeline.advance_product(product, artifact_path=artifact, qa_notes="QA passed") == "ready"
    with pytest.raises(PermissionError, match="zgody"):
        pipeline.advance_product(product)
    assert pipeline.advance_product(product, approved_delivery=True) == "delivered"


def test_product_builder_rejects_unsafe_cta_url(tmp_path):
    pipeline = BusinessPipeline(tmp_path / "business.db", workspace=tmp_path / "workspace")
    product = pipeline.create_product("Site", "Description")
    pipeline.advance_product(product)
    pipeline.advance_product(product)
    with pytest.raises(ValueError, match="HTTPS"):
        pipeline.build_static_site(product, headline="Title", body="Text", cta_url="javascript:alert(1)")


def test_lead_pipeline_tracks_local_sales_funnel(tmp_path):
    pipeline = BusinessPipeline(tmp_path / "business.db")
    lead = pipeline.add_lead("Example Ltd", "Website", estimated_value_minor=250000)
    pipeline.update_lead(lead, "qualified", "Asked for a quote")
    rows = pipeline.list_leads("qualified")
    assert len(rows) == 1
    assert rows[0]["company"] == "Example Ltd"
    assert rows[0]["estimated_value_minor"] == 250000


def test_linux_sandbox_command_disables_network_and_limits_writable_mounts(tmp_path):
    import sys
    from security.approval import ApprovalManager
    from tools.managed_executor import ManagedExecutor
    if not sys.platform.startswith("linux"):
        pytest.skip("bubblewrap backend is Linux-only")
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    script = workspace / "main.py"
    script.write_text("print('ok')", encoding="utf-8")
    executor = ManagedExecutor(workspace, approval_check=ApprovalManager().consume)
    command = executor._sandbox_command("bwrap", script)
    assert "--unshare-all" in command
    assert "--bind" in command
    assert "/workspace" in command
    assert "--tmpfs" in command
    assert "--share-net" not in command


def test_agent_executes_only_registered_file_tool_calls(tmp_path):
    import json
    from agents.base import BaseAgent
    from tools.file_manager import FileManager
    from tools.test_runner import TestRunner
    from tools.tool_executor import ToolExecutor

    class FakeToolModel:
        def __init__(self):
            self.calls = 0

        def generate(self, messages):
            raise AssertionError("Tool-capable path should be used")

        def generate_with_tools(self, messages, tools):
            names = {item["function"]["name"] for item in tools}
            assert names == {"list_files", "read_file", "write_file", "validate_python_syntax", "validate_static_html"}
            self.calls += 1
            if self.calls == 1:
                return {"content": None, "tool_calls": [{
                    "id": "call-1",
                    "function": {"name": "write_file", "arguments": json.dumps({
                        "path": "deliverable.txt", "content": "Astra output"
                    })}
                }]}
            assert messages[-1]["role"] == "tool"
            assert messages[-1]["content"].endswith("deliverable.txt")
            return {"content": "Plik został zapisany.", "tool_calls": []}

    workspace = tmp_path / "workspace"
    files = FileManager(workspace)
    tools = ToolExecutor(file_manager=files, test_runner=TestRunner(workspace))
    agent = BaseAgent(model=FakeToolModel(), tools=tools)
    assert agent.run("Zapisz plik") == "Plik został zapisany."
    assert files.read_file("deliverable.txt") == "Astra output"


def test_two_scheduler_instances_cannot_run_same_due_job_twice(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    database = tmp_path / "shared-scheduler.db"
    first = PersistentScheduler(database)
    second = PersistentScheduler(database)
    first.add("shared", 60, run_immediately=True)
    observed = []

    def run(scheduler):
        return scheduler.run_due({"shared": lambda _: observed.append("ran")})

    with ThreadPoolExecutor(max_workers=2) as pool:
        counts = list(pool.map(run, [first, second]))
    assert sum(counts) == 1
    assert observed == ["ran"]



@pytest.mark.parametrize(
    "cta_url",
    ["https:example.com", "https://user:pass@example.com", "https://", "//evil.example", "#\n<script>",
     "https://127.0.0.1/contact", "https://10.0.0.8/contact",
     "https://example.com:8443/contact", "https://example.com../contact",
     "https://example.com.123/contact", "https://bad_label.example/contact",
     "https://localhost.localdomain/contact"],
)
def test_product_builder_rejects_malformed_or_credentialed_cta(tmp_path, cta_url):
    pipeline = BusinessPipeline(tmp_path / "business.db", workspace=tmp_path / "workspace")
    product = pipeline.create_product("Site", "Description")
    pipeline.advance_product(product)
    pipeline.advance_product(product)
    with pytest.raises(ValueError):
        pipeline.build_static_site(product, headline="Title", body="Text", cta_url=cta_url)


def test_crm_rejects_invalid_or_unbounded_lead_values(tmp_path):
    pipeline = BusinessPipeline(tmp_path / "business.db")
    with pytest.raises(TypeError):
        pipeline.add_lead("Acme", "Need", estimated_value_minor=True)
    with pytest.raises(ValueError):
        pipeline.add_lead("Acme", "Need", estimated_value_minor=10**13)
    with pytest.raises(ValueError):
        pipeline.add_lead("x" * 201, "Need")
    with pytest.raises(TypeError):
        pipeline.update_lead("missing", "new", notes=[])


def test_scheduler_lease_heartbeat_and_token_migration(tmp_path):
    import sqlite3

    database = tmp_path / "legacy-scheduler.db"
    db = sqlite3.connect(database)
    db.execute("""CREATE TABLE scheduled_jobs(
        id TEXT PRIMARY KEY,name TEXT NOT NULL,interval_seconds INTEGER NOT NULL,
        payload_json TEXT NOT NULL,next_run TEXT NOT NULL,enabled INTEGER NOT NULL DEFAULT 1,
        last_error TEXT,lease_until TEXT,attempts INTEGER NOT NULL DEFAULT 0,last_started TEXT
    )""")
    db.commit()
    db.close()
    scheduler = PersistentScheduler(database, lease_seconds=30)
    with closing(sqlite3.connect(database)) as check_db, check_db:
        columns = {row[1] for row in check_db.execute("PRAGMA table_info(scheduled_jobs)")}
    assert "lease_token" in columns
    job_id = scheduler.add("long", 60, run_immediately=True)
    observed = []
    assert scheduler.run_due({"long": lambda _: observed.append("done")}) == 1
    assert observed == ["done"]
    assert scheduler.list()[0]["lease_token"] is None
    assert scheduler.list()[0]["lease_until"] is None


def test_scheduler_rejects_non_boolean_enable_flag(tmp_path):
    scheduler = PersistentScheduler(tmp_path / "scheduler.db")
    job_id = scheduler.add("job", 60)
    with pytest.raises(TypeError):
        scheduler.set_enabled(job_id, 1)


def test_scheduler_renews_long_running_lease(tmp_path):
    import time
    from datetime import datetime

    scheduler = PersistentScheduler(tmp_path / "heartbeat.db", lease_seconds=30)
    scheduler.heartbeat_seconds = 0.01
    scheduler.add("long", 60, run_immediately=True)
    observed = []

    def handler(_):
        first = datetime.fromisoformat(scheduler.list()[0]["lease_until"])
        deadline = time.monotonic() + 2.0
        second = first
        while time.monotonic() < deadline:
            time.sleep(0.01)
            second = datetime.fromisoformat(scheduler.list()[0]["lease_until"])
            if second > first:
                break
        observed.extend([first, second])

    assert scheduler.run_due({"long": handler}) == 1
    assert observed[1] > observed[0]


def test_stale_scheduler_worker_cannot_overwrite_new_claim(tmp_path):
    import threading
    import time

    database = tmp_path / "fencing.db"
    first = PersistentScheduler(database, lease_seconds=30)
    second = PersistentScheduler(database, lease_seconds=30)
    first.lease_seconds = 0.05
    first.heartbeat_seconds = 100
    second.lease_seconds = 0.05
    second.heartbeat_seconds = 100
    first.add("shared", 60, run_immediately=True)
    started = threading.Event()
    release = threading.Event()
    first_result = []

    def slow_handler(_):
        started.set()
        release.wait(timeout=2)

    thread = threading.Thread(target=lambda: first_result.append(first.run_due({"shared": slow_handler})))
    thread.start()
    assert started.wait(timeout=2)
    time.sleep(0.08)
    assert second.run_due({"shared": lambda _: None}) == 1
    release.set()
    thread.join(timeout=2)
    assert not thread.is_alive()
    assert first_result == [0]
    row = second.list()[0]
    assert row["lease_token"] is None
    assert row["last_error"] is None


def test_product_delivery_rejects_artifact_modified_after_qa(tmp_path):
    import pytest
    from business.pipeline import BusinessPipeline

    workspace = tmp_path / "workspace"
    pipeline = BusinessPipeline(tmp_path / "business.db", workspace=workspace)
    product = pipeline.create_product("Integrity", "Check artifact hash")
    pipeline.advance_product(product)
    pipeline.advance_product(product)
    artifact = pipeline.build_static_site(product, headline="Integrity", body="Safe page")
    pipeline.advance_product(product, qa_notes="Manual review completed")
    pipeline.advance_product(product, artifact_path=artifact, qa_notes="Automated QA completed")
    path = workspace / artifact
    original = path.read_bytes()
    path.write_bytes(original.replace(b"Safe page", b"Changed after QA"))
    with pytest.raises(ValueError, match="zmienił się"):
        pipeline.advance_product(product, approved_delivery=True)
    assert pipeline.list_products()[0]["status"] == "ready"
    path.write_bytes(original)
    assert pipeline.advance_product(product, approved_delivery=True) == "delivered"


def test_product_builder_rejects_invalid_port_and_backslash_cta(tmp_path):
    pipeline = BusinessPipeline(tmp_path / "business.db", workspace=tmp_path / "workspace")
    product = pipeline.create_product("Site", "Description")
    pipeline.advance_product(product)
    pipeline.advance_product(product)
    for url in ("https://example.com:invalid/path", r"https://example.com\\@evil.example/"):
        with pytest.raises(ValueError):
            pipeline.build_static_site(product, headline="Title", body="Text", cta_url=url)


def test_product_schema_migrates_existing_database_without_artifact_hash(tmp_path):
    import sqlite3
    from datetime import datetime, timezone

    database = tmp_path / "legacy-business.db"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    artifact = workspace / "legacy.html"
    artifact.write_text(
        '<!doctype html><html lang="pl"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width"><title>Legacy</title>'
        '</head><body><main><h1>Legacy</h1><a href="#x">x</a></main></body></html>',
        encoding="utf-8",
    )
    product_id = "legacy-product"
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("""CREATE TABLE products(
            id TEXT PRIMARY KEY,title TEXT NOT NULL,description TEXT NOT NULL,
            status TEXT NOT NULL,artifact_path TEXT,qa_notes TEXT,updated_at TEXT NOT NULL
        )""")
        db.execute(
            "INSERT INTO products VALUES (?,?,?,'ready',?,?,?)",
            (product_id, "Legacy", "Existing record", "legacy.html", "Previously QA'd",
             datetime.now(timezone.utc).isoformat()),
        )
    pipeline = BusinessPipeline(database, workspace=workspace)
    assert pipeline.advance_product(product_id, approved_delivery=True) == "delivered"
    row = pipeline.list_products()[0]
    assert len(row["artifact_sha256"]) == 64



def test_csv_prospect_import_adds_valid_rows_skips_duplicates_and_rejects_bad_urls(tmp_path):
    pipeline = BusinessPipeline(tmp_path / "crm.db", workspace=tmp_path / "workspace")
    csv_path = tmp_path / "prospects.csv"
    csv_path.write_text(
        "company,need,contact,source,source_url\n"
        "Salon A,Nowa strona,owner@example.com,katalog,https://example.com/salon-a\n"
        "Salon A,Duplikat,owner@example.com,katalog,https://example.com/salon-a\n"
        "Salon B,Automatyzacja,,,\n"
        "Salon C,Nowa aplikacja,,katalog,http://insecure.example\n",
        encoding="utf-8",
    )
    result = pipeline.import_leads_csv(csv_path)
    assert result["created"] == 2
    assert result["duplicates"] == 1
    assert result["rejected"] == 1
    assert len(result["errors"]) == 1
    assert len(pipeline.list_leads()) == 2
    assert all(lead["status"] == "new" for lead in pipeline.list_leads())


def test_csv_prospect_import_deduplicates_against_existing_crm(tmp_path):
    pipeline = BusinessPipeline(tmp_path / "crm.db", workspace=tmp_path / "workspace")
    pipeline.add_lead("Salon A", "Nowa strona", source="manual")
    csv_path = tmp_path / "prospects.csv"
    csv_path.write_text("company,need\nSalon A,Inny zakres\nSalon B,Nowa strona\n", encoding="utf-8")
    result = pipeline.import_leads_csv(csv_path)
    assert result["created"] == 1
    assert result["duplicates"] == 1


def test_csv_prospect_import_enforces_file_size_headers_and_row_limit(tmp_path):
    pipeline = BusinessPipeline(tmp_path / "crm.db", workspace=tmp_path / "workspace")
    empty = tmp_path / "empty.csv"
    empty.write_text("name,contact\nA,B\n", encoding="utf-8")
    with pytest.raises(ValueError):
        pipeline.import_leads_csv(empty)
    too_many = tmp_path / "too-many.csv"
    too_many.write_text("company,need\n" + "A,Need\n" * 501, encoding="utf-8")
    with pytest.raises(ValueError):
        pipeline.import_leads_csv(too_many)
    too_large = tmp_path / "too-large.csv"
    too_large.write_bytes(b"x" * (5 * 1024 * 1024 + 1))
    with pytest.raises(ValueError):
        pipeline.import_leads_csv(too_large)


def test_csv_prospect_import_rejects_invalid_encoding(tmp_path):
    pipeline = BusinessPipeline(tmp_path / "crm.db", workspace=tmp_path / "workspace")
    path = tmp_path / "invalid.csv"
    path.write_bytes(b"company,need\n\xff")
    with pytest.raises(ValueError):
        pipeline.import_leads_csv(path)



def test_csv_prospect_import_rejects_missing_fields_without_crashing(tmp_path):
    pipeline = BusinessPipeline(tmp_path / "crm.db", workspace=tmp_path / "workspace")
    path = tmp_path / "missing.csv"
    path.write_text("company,need,contact,source,source_url\nSalon A\n,Need,\nSalon B,Need\n", encoding="utf-8")
    result = pipeline.import_leads_csv(path)
    assert result["created"] == 1
    assert result["rejected"] == 2
    assert len(result["errors"]) == 2
