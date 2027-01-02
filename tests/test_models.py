from __future__ import annotations

import json
from decimal import Decimal

import pytest

import models.client as client_module
from config.model_config import ModelConfig
from models.budget import BudgetLedger, BudgetExceededError
from models.client import ModelDisabledError, RemoteModelClient


def _configure_enabled(monkeypatch, tmp_path):
    monkeypatch.setenv("AI_ENABLED", "true")
    monkeypatch.setenv("AI_API_KEY", "unit-test-secret")
    monkeypatch.setenv("AI_INPUT_USD_PER_MILLION", "1")
    monkeypatch.setenv("AI_OUTPUT_USD_PER_MILLION", "2")
    monkeypatch.setenv("AI_USD_PLN_RATE", "4")
    return BudgetLedger(tmp_path / "model-budget.sqlite3", monthly_limit_pln="5")


class _Response:
    headers = {}

    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def raise_for_status(self):
        return None

    def iter_bytes(self):
        yield json.dumps(self.body).encode("utf-8")


class _HttpClient:
    body = {"choices": [{"message": {"role": "assistant", "content": "Odpowiedź testowa"}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 3}}
    calls = []

    def __init__(self, **kwargs):
        self.kwargs = kwargs

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def stream(self, method, url, *, headers, json):
        type(self).calls.append((method, url, headers, json))
        return _Response(type(self).body)


def test_remote_model_client_is_disabled_by_default_and_sends_no_request(monkeypatch, tmp_path):
    monkeypatch.setenv("AI_ENABLED", "false")
    monkeypatch.setenv("AI_API_KEY", "unit-test-secret")
    monkeypatch.setattr(client_module.httpx, "Client", lambda **_kwargs: pytest.fail("network must stay disabled"))
    client = RemoteModelClient(ModelConfig(model="test-model"), BudgetLedger(tmp_path / "budget.db"))

    with pytest.raises(ModelDisabledError, match="wyłączony"):
        client.generate([{"role": "user", "content": "hello"}])


def test_remote_model_client_sends_bounded_openrouter_request_and_settles_usage(monkeypatch, tmp_path):
    ledger = _configure_enabled(monkeypatch, tmp_path)
    _HttpClient.calls = []
    _HttpClient.body = {
        "choices": [{"message": {"role": "assistant", "content": "Odpowiedź testowa"}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 3},
    }
    monkeypatch.setattr(client_module.httpx, "Client", _HttpClient)
    config = ModelConfig(model="provider/model", max_output_tokens=20)
    client = RemoteModelClient(config, ledger)

    result = client.generate([{"role": "user", "content": "hello"}])

    assert result == "Odpowiedź testowa"
    method, url, headers, payload = _HttpClient.calls[0]
    assert method == "POST"
    assert url == "https://openrouter.ai/api/v1/chat/completions"
    assert headers["Authorization"] == "Bearer unit-test-secret"
    assert headers["X-Title"] == "Astra AI"
    assert payload["model"] == "provider/model"
    assert payload["max_tokens"] == 20
    assert ledger.status()["committed_pln"] == str(Decimal(10 * 1 + 3 * 2) / Decimal(1_000_000) * 4)


def test_remote_model_client_rejects_missing_credentials_and_unpriced_calls(monkeypatch, tmp_path):
    ledger = _configure_enabled(monkeypatch, tmp_path)
    monkeypatch.delenv("AI_API_KEY")
    client = RemoteModelClient(ModelConfig(model="test-model"), ledger)
    with pytest.raises(ModelDisabledError, match="klucza API"):
        client.generate([{"role": "user", "content": "hello"}])

    monkeypatch.setenv("AI_API_KEY", "unit-test-secret")
    monkeypatch.setenv("AI_INPUT_USD_PER_MILLION", "0")
    client = RemoteModelClient(ModelConfig(model="test-model"), ledger)
    with pytest.raises(ModelDisabledError, match="ceny tokenów"):
        client.generate([{"role": "user", "content": "hello"}])


def test_remote_model_client_charges_reservation_on_unknown_provider_outcome(monkeypatch, tmp_path):
    ledger = _configure_enabled(monkeypatch, tmp_path)

    class BrokenHttpClient(_HttpClient):
        def stream(self, *_args, **_kwargs):
            raise TimeoutError("provider outcome unknown")

    monkeypatch.setattr(client_module.httpx, "Client", BrokenHttpClient)
    client = RemoteModelClient(ModelConfig(model="test-model", max_output_tokens=20), ledger)

    with pytest.raises(TimeoutError, match="outcome unknown"):
        client.generate([{"role": "user", "content": "hello"}])

    assert Decimal(ledger.status()["committed_pln"]) > 0


def test_remote_model_client_rejects_budget_exhaustion_before_network(monkeypatch, tmp_path):
    monkeypatch.setenv("AI_ENABLED", "true")
    monkeypatch.setenv("AI_API_KEY", "unit-test-secret")
    monkeypatch.setenv("AI_INPUT_USD_PER_MILLION", "1000000")
    monkeypatch.setenv("AI_OUTPUT_USD_PER_MILLION", "1000000")
    monkeypatch.setenv("AI_USD_PLN_RATE", "4")
    ledger = BudgetLedger(tmp_path / "budget.db", monthly_limit_pln="1")
    monkeypatch.setattr(client_module.httpx, "Client", lambda **_kwargs: pytest.fail("budget must block request"))
    client = RemoteModelClient(ModelConfig(model="test-model", max_output_tokens=20), ledger)

    with pytest.raises(BudgetExceededError):
        client.generate([{"role": "user", "content": "hello"}])

    assert ledger.status()["committed_pln"] == "0"


def test_budget_ledger_rejects_unrepresentable_settlement_without_losing_reservation(tmp_path):
    ledger = BudgetLedger(tmp_path / "settlement-bound.db", monthly_limit_pln="5")
    reservation = ledger.reserve(Decimal("1.00"))

    with pytest.raises(ValueError, match="0–1 000 000 000 PLN"):
        ledger.settle(reservation, Decimal("1000000000.01"))

    # Validation happens before mutation: the reservation can still be settled.
    ledger.settle(reservation, Decimal("1.25"))
    assert ledger.status()["committed_pln"] == "1.25"


def test_budget_status_exposes_provider_cost_overrun(tmp_path):
    ledger = BudgetLedger(tmp_path / "overrun.db", monthly_limit_pln="5")
    reservation = ledger.reserve(Decimal("1.00"))
    ledger.settle(reservation, Decimal("6.25"))

    status = ledger.status()
    assert status["committed_pln"] == "6.25"
    assert status["remaining_pln"] == "0"
    assert status["over_budget_pln"] == "1.25"


def test_budget_ledger_closes_connection_when_transaction_begin_fails(monkeypatch, tmp_path):
    import sqlite3
    import models.budget as budget_module

    ledger = BudgetLedger(tmp_path / "begin-failure.db")
    class FailingConnection:
        closed = False

        def execute(self, statement, *_args):
            if statement == "BEGIN IMMEDIATE":
                raise sqlite3.OperationalError("database is locked")
            return self

        def rollback(self):
            return None

        def close(self):
            self.closed = True

    connection = FailingConnection()
    monkeypatch.setattr(budget_module.sqlite3, "connect", lambda *_args, **_kwargs: connection)

    with pytest.raises(sqlite3.OperationalError, match="locked"):
        ledger.status()
    assert connection.closed is True
