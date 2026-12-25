from __future__ import annotations

import csv
from datetime import datetime, timezone

import pytest

from automation.recipes import CsvReportAutomation
from business.analytics import LocalAnalytics
from business.pipeline import BusinessPipeline
from business.projects import ProjectStore
from business.treasury import TreasuryStore
from storage.finance_store import FinanceStore


def test_product_factory_project_metadata_is_readable_but_workspace_path_is_immutable(tmp_path):
    store = ProjectStore(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    project = store.create("Projekt", "Opis")
    original_path = project["workspace_path"]
    updated = store.update_project(project["id"], name="Nowa nazwa", description="Nowy opis")
    assert updated["name"] == "Nowa nazwa"
    assert updated["description"] == "Nowy opis"
    assert updated["workspace_path"] == original_path
    assert store.get_project(project["id"]) == updated
    with pytest.raises(ValueError):
        store.get_project("../escape")
    with pytest.raises(ValueError):
        store.update_project(project["id"], name="x" * 121)
    with pytest.raises(ValueError):
        store.update_project(project["id"])


def test_crm_rejects_bad_status_and_truncated_notes_instead_of_silently_mutating(tmp_path):
    pipeline = BusinessPipeline(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    lead_id = pipeline.add_lead("Firma", "Strona")
    with pytest.raises(ValueError):
        pipeline.update_lead(lead_id, ["won"])
    with pytest.raises(ValueError):
        pipeline.update_lead(lead_id, "won", "x" * 4001)
    with pytest.raises(ValueError):
        pipeline.update_lead(lead_id, "won", "bad\x00note")
    assert pipeline.list_leads()[0]["status"] == "new"


@pytest.mark.parametrize("amount", [True, 1.25, 0.001, "NaN", "Infinity", "999999999999999999999999999"])
def test_finance_ledger_rejects_ambiguous_or_out_of_range_amounts(tmp_path, amount):
    store = FinanceStore(tmp_path / "astra.db")
    with pytest.raises(ValueError):
        store.add_entry("income", amount, "PLN", "sales")


def test_finance_ledger_validates_currency_description_and_limit(tmp_path):
    store = FinanceStore(tmp_path / "astra.db")
    for currency in ("PLN;DROP", "PL ", "PLN1"):
        with pytest.raises(ValueError):
            store.add_entry("income", "1.00", currency, "sales")
    with pytest.raises(ValueError):
        store.add_entry("income", "1.00", "PLN", "sales", "x" * 1001)
    with pytest.raises(ValueError):
        store.list_entries(True)
    with pytest.raises(ValueError):
        store.summary("PLN;DROP")


def test_automation_csv_strict_mode_rejects_malformed_quoted_records(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "broken.csv").write_text('name,amount\n"unterminated,10\n', encoding="utf-8")
    with pytest.raises(csv.Error):
        CsvReportAutomation(workspace).run({"source_path": "broken.csv", "output_path": "report.md"})
    assert not (workspace / "report.md").exists()


def test_analytics_snapshot_is_aggregate_only_and_does_not_allocate_funds(tmp_path):
    db, workspace = tmp_path / "astra.db", tmp_path / "workspace"
    pipeline = BusinessPipeline(db, workspace=workspace)
    projects = ProjectStore(db, workspace=workspace)
    finance, treasury = FinanceStore(db), TreasuryStore(db)
    pipeline.add_lead("Poufna Firma", "Opis potrzeby", "private@example.test", estimated_value_minor=12500)
    product_id = pipeline.create_product("Strona", "Opis")
    pipeline.advance_product(product_id)
    projects.create("Projekt poufny", "Prywatny opis")
    finance.add_entry("income", "100.00", "PLN", "income")
    finance.add_entry("expense", "25.00", "PLN", "hosting")

    analytics = LocalAnalytics(pipeline=pipeline, projects=projects, finance=finance, treasury=treasury)
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    snapshot = analytics.snapshot(month=month)
    assert snapshot["sales"]["total"] == 1
    assert snapshot["projects"]["total"] == 1
    assert snapshot["products"]["by_status"] == {"scoped": 1}
    assert snapshot["finance"]["balance_minor"] == 7500
    assert snapshot["treasury"]["net_profit_minor"] == 7500
    assert treasury.list_allocations() == []
    rendered = repr(snapshot)
    for private_value in ("private@example.test", "Poufna Firma", "Opis potrzeby", "Projekt poufny"):
        assert private_value not in rendered


def test_analytics_rejects_missing_store_contracts():
    with pytest.raises(TypeError):
        LocalAnalytics(pipeline=object(), projects=object(), finance=object(), treasury=object())


def test_project_count_avoids_loading_project_descriptions(tmp_path, monkeypatch):
    store = ProjectStore(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    store.create("Projekt A", "Opis A")
    store.create("Projekt B", "Opis B")
    monkeypatch.setattr(store, "list_projects", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("should not load rows")))
    assert store.count_projects() == 2


def test_finance_currency_is_normalized_after_validation(tmp_path):
    store = FinanceStore(tmp_path / "astra.db")
    entry = store.add_entry("income", "1.00", " pln ", "test")
    assert entry.currency == "PLN"
    assert store.summary("PLN")["balance_minor"] == 100


def test_finance_ledger_caps_aggregate_per_currency_and_kind_across_instances(tmp_path):
    database = tmp_path / "finance-overflow.db"
    first, second = FinanceStore(database), FinanceStore(database)
    first.add_entry("income", "92233720368547758.00", "PLN", "large")
    with pytest.raises(ValueError, match="bezpieczny zakres"):
        second.add_entry("income", "0.08", "PLN", "overflow")
    second.add_entry("income", "0.07", "PLN", "remaining")
    assert first.summary("PLN")["income_minor"] == 9_223_372_036_854_775_807


def test_finance_ledger_keeps_income_and_expense_aggregates_independently_bounded(tmp_path):
    database = tmp_path / "finance-independent-totals.db"
    ledger = FinanceStore(database)
    maximum = "92233720368547758.00"
    ledger.add_entry("income", maximum, "PLN", "income")
    ledger.add_entry("expense", maximum, "PLN", "expense")
    assert ledger.summary("PLN")["balance_minor"] == 0
    preview = TreasuryStore(database).preview("2026-12")
    assert preview["net_profit_minor"] == 0


def test_local_analytics_snapshot_can_be_persisted_and_retrieved_without_pii(tmp_path):
    from business.analytics_history import AnalyticsHistoryStore

    database, workspace = tmp_path / "astra.db", tmp_path / "workspace"
    pipeline = BusinessPipeline(database, workspace=workspace)
    projects = ProjectStore(database, workspace=workspace)
    finance, treasury = FinanceStore(database), TreasuryStore(database)
    pipeline.add_lead("Private Company", "Private need", "private@example.test", estimated_value_minor=10000)
    projects.create("Private Project", "Private description")
    finance.add_entry("income", "100.00", "PLN", "verified")
    snapshot = LocalAnalytics(
        pipeline=pipeline, projects=projects, finance=finance, treasury=treasury
    ).snapshot(month="2026-12")
    history = AnalyticsHistoryStore(database)
    history.record(snapshot)
    stored = history.list_history(month="2026-12")[0]
    assert stored["sales"]["total"] == 1
    assert stored["projects_total"] == 1
    assert stored["income_minor"] == 10000
    assert all(value not in repr(stored) for value in (
        "Private Company", "Private need", "private@example.test", "Private Project", "Private description"
    ))
