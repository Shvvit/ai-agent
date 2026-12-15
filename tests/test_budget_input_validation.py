from __future__ import annotations

from decimal import Decimal

import pytest

from models.budget import BudgetLedger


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
