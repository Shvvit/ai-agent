from __future__ import annotations

from decimal import Decimal

import pytest

from models.budget import BudgetExceededError, BudgetLedger


@pytest.mark.parametrize("amount", [1.0, 1, "1.00", True, Decimal("NaN"), Decimal("Infinity"), Decimal("0"), Decimal("-1")])
def test_budget_reserve_rejects_non_decimal_or_invalid_amounts(tmp_path, amount):
    ledger = BudgetLedger(tmp_path / "astra.db")
    with pytest.raises(ValueError):
        ledger.reserve(amount)


@pytest.mark.parametrize("amount", [1.0, 1, "1.00", True, Decimal("NaN"), Decimal("Infinity"), Decimal("-0.01")])
def test_budget_settle_rejects_non_decimal_or_invalid_actual_cost(tmp_path, amount):
    ledger = BudgetLedger(tmp_path / "astra.db")
    reservation = ledger.reserve(Decimal("1.00"))
    with pytest.raises(ValueError):
        ledger.settle(reservation, amount)


def test_budget_settle_accepts_finite_nonnegative_decimal(tmp_path):
    ledger = BudgetLedger(tmp_path / "astra.db")
    reservation = ledger.reserve(Decimal("1.00"))
    ledger.settle(reservation, Decimal("0.75"))
    assert ledger.status()["committed_pln"] == "0.75"


@pytest.mark.parametrize("reservation_id", ["", "x" * 65, None, 123])
def test_budget_settle_rejects_invalid_reservation_identifier(tmp_path, reservation_id):
    ledger = BudgetLedger(tmp_path / "astra.db")
    with pytest.raises(ValueError):
        ledger.settle(reservation_id)


@pytest.mark.parametrize("limit", [True, False, None, 1.5, "x" * 65, "NaN", "Infinity", "0", "-1", "1000000000.01"])
def test_budget_constructor_rejects_invalid_or_unbounded_monthly_limit(tmp_path, limit):
    with pytest.raises(ValueError):
        BudgetLedger(tmp_path / "astra.db", monthly_limit_pln=limit)


def test_budget_constructor_accepts_bounded_decimal_limit(tmp_path):
    ledger = BudgetLedger(tmp_path / "astra.db", monthly_limit_pln="1000000000")
    assert ledger.status()["limit_pln"] == "1000000000"


def test_budget_reserve_rejects_amount_above_limit_before_integer_conversion(tmp_path):
    ledger = BudgetLedger(tmp_path / "astra.db", monthly_limit_pln="30")
    with pytest.raises(BudgetExceededError, match="limit"):
        ledger.reserve(Decimal("1e100000"))
