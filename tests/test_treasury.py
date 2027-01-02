from __future__ import annotations

import pytest
from datetime import datetime, timezone

from business.treasury import DEFAULT_SPLIT_BPS, TreasuryStore
from storage.finance_store import FinanceStore


_CURRENT_MONTH = datetime.now(timezone.utc).strftime("%Y-%m")


def test_default_profit_split_is_owner_focused_and_exact(tmp_path):
    treasury = TreasuryStore(tmp_path / "astra.db")
    assert treasury.get_split() == DEFAULT_SPLIT_BPS
    assert sum(treasury.get_split().values()) == 10_000
    assert treasury.get_split()["owner"] == 6_000


def test_custom_split_validation_and_persistence(tmp_path):
    db = tmp_path / "astra.db"
    treasury = TreasuryStore(db)
    split = {"owner": 7000, "reserve": 1000, "growth": 1000, "operations": 1000}
    assert treasury.set_split(split) == split
    assert TreasuryStore(db).get_split() == split
    with pytest.raises(ValueError):
        treasury.set_split({"owner": 7000, "reserve": 1000, "growth": 1000, "operations": 500})


@pytest.mark.parametrize("split", [
    {"owner": True, "reserve": 0, "growth": 0, "operations": 10000},
    {"owner": -1, "reserve": 1, "growth": 0, "operations": 10000},
    {"owner": 10000, "reserve": 0, "growth": 0},
])
def test_invalid_split_is_rejected(tmp_path, split):
    with pytest.raises(ValueError):
        TreasuryStore(tmp_path / "astra.db").set_split(split)


def test_preview_and_allocate_net_profit_after_expenses(tmp_path):
    db = tmp_path / "astra.db"
    ledger = FinanceStore(db)
    ledger.add_entry("income", "1000.00", "PLN", "client_payment")
    ledger.add_entry("expense", "200.00", "PLN", "hosting_and_tax")
    treasury = TreasuryStore(db)
    preview = treasury.preview(_CURRENT_MONTH)
    assert preview["net_profit_minor"] == 80_000
    assert preview["shares_minor"] == {
        "owner": 48_000, "reserve": 12_000, "growth": 12_000, "operations": 8_000
    }
    allocation = treasury.allocate(_CURRENT_MONTH)
    assert allocation.net_profit_minor == 80_000
    assert sum(allocation.shares_minor.values()) == 80_000
    assert treasury.list_allocations()[0] == allocation


def test_allocation_is_idempotency_guarded_and_snapshot_immutable(tmp_path):
    db = tmp_path / "astra.db"
    FinanceStore(db).add_entry("income", "1.01", "PLN", "client_payment")
    treasury = TreasuryStore(db)
    allocation = treasury.allocate(_CURRENT_MONTH)
    treasury.set_split({"owner": 10000, "reserve": 0, "growth": 0, "operations": 0})
    assert treasury.list_allocations()[0] == allocation
    with pytest.raises(ValueError, match="już rozliczony"):
        treasury.allocate(_CURRENT_MONTH)


def test_no_loss_or_zero_profit_allocation(tmp_path):
    db = tmp_path / "astra.db"
    ledger = FinanceStore(db)
    ledger.add_entry("expense", "10.00", "PLN", "cost")
    treasury = TreasuryStore(db)
    assert treasury.preview(_CURRENT_MONTH)["net_profit_minor"] == -1000
    with pytest.raises(ValueError, match="dodatniego zysku"):
        treasury.allocate(_CURRENT_MONTH)


def test_largest_remainder_preserves_every_grosz(tmp_path):
    db = tmp_path / "astra.db"
    FinanceStore(db).add_entry("income", "0.01", "PLN", "client_payment")
    treasury = TreasuryStore(db)
    preview = treasury.preview(_CURRENT_MONTH)
    assert sum(preview["shares_minor"].values()) == 1
    assert preview["shares_minor"]["owner"] == 1


def test_currency_and_month_validation(tmp_path):
    treasury = TreasuryStore(tmp_path / "astra.db")
    with pytest.raises(ValueError):
        treasury.preview("2026-13")
    with pytest.raises(ValueError):
        treasury.preview(_CURRENT_MONTH, "PLN;DROP")


def test_treasury_net_profit_uses_separately_bounded_income_and_expense_sums(tmp_path):
    database = tmp_path / "treasury-extremes.db"
    ledger = FinanceStore(database)
    maximum = "92233720368547758.00"
    ledger.add_entry("income", maximum, "PLN", "income")
    ledger.add_entry("expense", maximum, "PLN", "expense")
    treasury = TreasuryStore(database)
    assert treasury.preview(_CURRENT_MONTH)["net_profit_minor"] == 0
    with pytest.raises(ValueError, match="dodatniego zysku"):
        treasury.allocate(_CURRENT_MONTH)



def test_treasury_allocation_concurrent_attempts_create_exactly_one_immutable_record(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    database = tmp_path / "treasury-concurrent.db"
    FinanceStore(database).add_entry("income", "1234.56", "PLN", "client_payment")
    stores = [TreasuryStore(database), TreasuryStore(database)]

    def allocate(store):
        try:
            return ("created", store.allocate(_CURRENT_MONTH))
        except ValueError as exc:
            return ("rejected", str(exc))

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(allocate, stores))

    assert sorted(result[0] for result in results) == ["created", "rejected"]
    records = TreasuryStore(database).list_allocations()
    assert len(records) == 1
    assert sum(records[0].shares_minor.values()) == records[0].net_profit_minor
    assert records[0].net_profit_minor == 123456


def test_treasury_largest_remainder_conserves_cents_for_many_valid_splits(tmp_path):
    treasury = TreasuryStore(tmp_path / "treasury-rounding.db")
    splits = [
        {"owner": 3333, "reserve": 3333, "growth": 3333, "operations": 1},
        {"owner": 1, "reserve": 4999, "growth": 2500, "operations": 2500},
        {"owner": 2500, "reserve": 2500, "growth": 2500, "operations": 2500},
        {"owner": 0, "reserve": 0, "growth": 0, "operations": 10000},
    ]
    for split in splits:
        validated = treasury._validate_split(split)
        for profit in (1, 2, 3, 7, 99, 101, 10001, 99999999):
            shares = treasury._shares(profit, validated)
            assert all(isinstance(value, int) and value >= 0 for value in shares.values())
            assert sum(shares.values()) == profit
