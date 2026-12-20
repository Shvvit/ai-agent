from __future__ import annotations

import pytest

from business.analytics_history import AnalyticsHistoryStore


def _snapshot():
    return {
        "scope": "local_aggregate_only",
        "sales": {
            "total": 2,
            "by_status": {"new": 1, "won": 1},
            "open_estimated_value_minor": 5000,
            "won_estimated_value_minor": 2500,
            "average_record_completeness": 42.5,
        },
        "projects": {"total": 3},
        "products": {"total": 2, "by_status": {"scoped": 1, "ready": 1}},
        "finance": {"currency": "PLN", "income_minor": 10000, "expense_minor": 2000, "balance_minor": 8000},
        "treasury": {
            "month": "2026-12", "currency": "PLN", "net_profit_minor": 8000,
            "shares_minor": {"owner": 4000, "reserve": 2000, "growth": 1000, "operations": 1000},
            "already_allocated": False,
        },
        "private_customer_email": "must-not-be-persisted@example.test",
        "private_project_description": "must-not-be-persisted",
    }


def test_analytics_history_persists_only_aggregate_whitelist(tmp_path):
    database = tmp_path / "astra.db"
    history = AnalyticsHistoryStore(database)
    identifier = history.record(_snapshot())
    rows = history.list_history()
    assert rows[0]["id"] == identifier
    assert rows[0]["month"] == "2026-12"
    assert rows[0]["sales"]["total"] == 2
    assert rows[0]["projects_total"] == 3
    assert rows[0]["products_by_status"] == {"ready": 1, "scoped": 1}
    assert rows[0]["balance_minor"] == 8000
    assert "private_customer_email" not in repr(rows[0])
    assert "must-not-be-persisted" not in repr(rows[0])


def test_analytics_history_filters_month_and_enforces_bounded_retention(tmp_path):
    history = AnalyticsHistoryStore(tmp_path / "astra.db", retention=2)
    first = history.record(_snapshot())
    second = history.record(_snapshot())
    third = history.record(_snapshot())
    rows = history.list_history(limit=10, month="2026-12")
    assert [row["id"] for row in rows] == [third, second]
    assert len(history.list_history(limit=1)) == 1
    assert history.list_history(month="2026-11") == []


@pytest.mark.parametrize("retention", [0, -1, 3651, True])
def test_analytics_history_rejects_invalid_retention(tmp_path, retention):
    with pytest.raises(ValueError):
        AnalyticsHistoryStore(tmp_path / "astra.db", retention=retention)


def test_analytics_history_rejects_invalid_month_and_limit(tmp_path):
    history = AnalyticsHistoryStore(tmp_path / "astra.db")
    for kwargs in ({"limit": 0}, {"limit": 101}, {"limit": True}, {"month": "2026-13"}):
        with pytest.raises(ValueError):
            history.list_history(**kwargs)


def test_analytics_history_rejects_untrusted_non_aggregate_payloads(tmp_path):
    history = AnalyticsHistoryStore(tmp_path / "astra.db")
    snapshot = _snapshot()
    snapshot["scope"] = "customer_records"
    with pytest.raises(ValueError):
        history.record(snapshot)
    snapshot = _snapshot()
    snapshot["sales"]["total"] = True
    with pytest.raises(ValueError):
        history.record(snapshot)
    snapshot = _snapshot()
    snapshot["treasury"]["currency"] = "PLŁ"
    with pytest.raises(ValueError):
        history.record(snapshot)
    assert history.list_history() == []


def test_analytics_history_rejects_inconsistent_aggregate_totals(tmp_path):
    history = AnalyticsHistoryStore(tmp_path / "astra.db")
    snapshot = _snapshot()
    snapshot["sales"]["by_status"]["new"] = 0
    with pytest.raises(ValueError):
        history.record(snapshot)
    snapshot = _snapshot()
    snapshot["finance"]["balance_minor"] = 1
    with pytest.raises(ValueError):
        history.record(snapshot)
    snapshot = _snapshot()
    snapshot["finance"]["currency"] = "EUR"
    with pytest.raises(ValueError):
        history.record(snapshot)
    assert history.list_history() == []
