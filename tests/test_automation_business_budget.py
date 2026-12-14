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
    with pytest.raises(ValueError, match="kontroli jakości"):
        pipeline.advance_product(product)
    assert pipeline.advance_product(product, qa_notes="Automated checks passed") == "qa"
    with pytest.raises(ValueError, match="artefaktu"):
        pipeline.advance_product(product, qa_notes="QA passed")
    artifact = pipeline.build_static_site(product, headline="<Landing>", body="A & B")
    assert "&lt;Landing&gt;" in (workspace / artifact).read_text(encoding="utf-8")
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
