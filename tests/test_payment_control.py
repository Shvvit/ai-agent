from datetime import date

import pytest

from business.payment_control import PaymentControlError, PaymentControlStore


def _settled(store, event_id="evt-1", payment_id="pay-1", amount=25000):
    return store.record_signed_payment_event(
        event={"type": "payment.succeeded"},
        provider_event_id=event_id,
        provider_payment_id=payment_id,
        order_id="order-1",
        amount_minor=amount,
        currency="PLN",
        signature_verified=True,
    )


def test_signed_settlement_creates_real_ledger_income_once(tmp_path):
    store = PaymentControlStore(tmp_path / "money.db")
    result = _settled(store)
    assert result["recorded"] is True
    assert store.balance()["available_minor"] == 25000
    assert _settled(store)["duplicate"] is True
    assert store.balance()["income_minor"] == 25000


def test_rejects_unverified_or_non_success_payment(tmp_path):
    store = PaymentControlStore(tmp_path / "money.db")
    with pytest.raises(PaymentControlError):
        store.record_signed_payment_event(
            event={"type": "payment.succeeded"}, provider_event_id="evt",
            provider_payment_id="pay", order_id="order", amount_minor=100,
            currency="PLN", signature_verified=False,
        )
    with pytest.raises(PaymentControlError):
        store.record_signed_payment_event(
            event={"type": "payment.pending"}, provider_event_id="evt",
            provider_payment_id="pay", order_id="order", amount_minor=100,
            currency="PLN", signature_verified=True,
        )
    assert store.balance()["income_minor"] == 0


def test_payment_idempotency_also_blocks_second_event_for_same_payment(tmp_path):
    store = PaymentControlStore(tmp_path / "money.db")
    _settled(store)
    result = _settled(store, event_id="evt-2", payment_id="pay-1")
    assert result == {"recorded": False, "duplicate": True, "reason": "payment"}
    assert store.balance()["income_minor"] == 25000

def test_payment_idempotency_rejects_reused_identifiers_with_conflicting_data(tmp_path):
    store = PaymentControlStore(tmp_path / "money.db")
    _settled(store)
    with pytest.raises(PaymentControlError, match="zdarzenia"):
        _settled(store, event_id="evt-1", payment_id="pay-other")
    with pytest.raises(PaymentControlError, match="płatności"):
        _settled(store, event_id="evt-2", payment_id="pay-1", amount=25001)
    assert store.balance()["income_minor"] == 25000


def test_payout_reserves_funds_and_requires_manual_approval(tmp_path, monkeypatch):
    store = PaymentControlStore(tmp_path / "money.db")
    monkeypatch.setenv("ASTRA_GUARDIAN_APPROVAL_TOKEN", "guardian-secret-token-that-is-at-least-32-chars")
    _settled(store)
    payout = store.request_payout(20000, "PLN", "Project account", "Hosting")
    assert payout["status"] == "pending_guardian_review"
    assert store.balance()["available_minor"] == 5000
    with pytest.raises(PaymentControlError):
        store.request_payout(5001, "PLN", "Project account", "Domain")
    with pytest.raises(PaymentControlError):
        store.approve_payout_for_manual_execution(payout["id"], "guardian", "wrong-token")
    approved = store.approve_payout_for_manual_execution(
        payout["id"], "parent-or-guardian", "guardian-secret-token-that-is-at-least-32-chars"
    )
    assert approved["status"] == "approved_manual_only"
    assert store.balance()["available_minor"] == 5000
    with pytest.raises(PaymentControlError):
        store.reconcile_manual_payout(payout["id"], "")
    paid = store.reconcile_manual_payout(payout["id"], "bank-transfer-reference")
    assert paid["status"] == "paid"
    assert store.balance()["ledger_balance_minor"] == 5000
    assert store.balance()["available_minor"] == 5000


def test_cannot_reconcile_unapproved_or_replay_payout(tmp_path, monkeypatch):
    store = PaymentControlStore(tmp_path / "money.db")
    monkeypatch.setenv("ASTRA_GUARDIAN_APPROVAL_TOKEN", "guardian-secret-token-that-is-at-least-32-chars")
    _settled(store)
    payout = store.request_payout(10000, "PLN", "Project account", "Hosting")
    with pytest.raises(PaymentControlError):
        store.reconcile_manual_payout(payout["id"], "reference")
    store.approve_payout_for_manual_execution(
        payout["id"], "parent-or-guardian", "guardian-secret-token-that-is-at-least-32-chars"
    )
    store.reconcile_manual_payout(payout["id"], "reference")
    with pytest.raises(PaymentControlError):
        store.reconcile_manual_payout(payout["id"], "reference-2")


def test_recurring_costs_create_one_review_request_per_month(tmp_path):
    store = PaymentControlStore(tmp_path / "money.db")
    _settled(store, amount=10000)
    schedule = store.add_recurring_cost("Hosting", 2500, "PLN", 5)
    first = store.queue_due_recurring_costs(date(2026, 12, 4))
    assert first == []
    queued = store.queue_due_recurring_costs(date(2026, 12, 5))
    assert len(queued) == 1
    assert queued[0]["purpose"] == "Hosting"
    assert queued[0]["status"] == "pending_guardian_review"
    assert store.queue_due_recurring_costs(date(2026, 12, 28)) == []
    next_month = store.queue_due_recurring_costs(date(2027, 1, 5))
    assert len(next_month) == 1
    assert next_month[0]["id"] != queued[0]["id"]


@pytest.mark.parametrize("amount,currency", [(True, "PLN"), (0, "PLN"), (-1, "PLN"), (100, "PLN;DROP")])
def test_money_validation_rejects_unsafe_values(tmp_path, amount, currency):
    store = PaymentControlStore(tmp_path / "money.db")
    with pytest.raises(PaymentControlError):
        store.request_payout(amount, currency, "Account", "Hosting")


def test_recurring_day_and_list_limit_validation(tmp_path):
    store = PaymentControlStore(tmp_path / "money.db")
    with pytest.raises(PaymentControlError):
        store.add_recurring_cost("Hosting", 100, "PLN", 31)
    with pytest.raises(PaymentControlError):
        store.list_payouts(0)


def test_payout_requests_cannot_overreserve_under_concurrency(tmp_path):
    import threading

    store = PaymentControlStore(tmp_path / "money.db")
    _settled(store, amount=10000)
    outcomes = []

    def reserve():
        try:
            outcomes.append(store.request_payout(7000, "PLN", "Account", "Hosting"))
        except PaymentControlError:
            outcomes.append("rejected")

    threads = [threading.Thread(target=reserve) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sum(item == "rejected" for item in outcomes) == 1
    assert store.balance()["available_minor"] == 3000



def test_recurring_costs_do_not_overreserve_when_balance_is_insufficient(tmp_path):
    store = PaymentControlStore(tmp_path / "money.db")
    store.add_recurring_cost("Hosting", 2500, "PLN", 5)
    assert store.queue_due_recurring_costs(date(2026, 12, 5)) == []
    assert store.balance()["reserved_minor"] == 0


def test_payment_event_validation_rejects_bad_identifiers_and_amounts(tmp_path):
    store = PaymentControlStore(tmp_path / "money.db")
    for kwargs in (
        {"provider_event_id": "", "provider_payment_id": "pay", "amount_minor": 100},
        {"provider_event_id": "evt", "provider_payment_id": "", "amount_minor": 100},
        {"provider_event_id": "evt", "provider_payment_id": "pay", "amount_minor": True},
    ):
        with pytest.raises(PaymentControlError):
            store.record_signed_payment_event(
                event={"type": "payment.succeeded"},
                order_id="order-1",
                currency="PLN",
                signature_verified=True,
                **kwargs,
            )
