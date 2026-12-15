from __future__ import annotations

import json
from decimal import Decimal

from config.model_config import ModelConfig
from models.client import RemoteModelClient


class RecordingLedger:
    def __init__(self):
        self.reserved = None
        self.settled = None

    def reserve(self, amount):
        self.reserved = amount
        return "reservation"

    def settle(self, reservation, amount=None):
        self.settled = (reservation, amount)


class FakeResponse:
    def raise_for_status(self):
        return None

    def json(self):
        return {"choices": [{"message": {"content": "ok"}}],
                "usage": {"prompt_tokens": 2, "completion_tokens": 1}}


class FakeHttpClient:
    def __init__(self, **kwargs):
        self.payload = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def post(self, url, *, headers, json):
        self.payload = json
        return FakeResponse()


def test_model_budget_reservation_includes_tool_schema(monkeypatch):
    import models.client as module

    monkeypatch.setenv("AI_ENABLED", "true")
    monkeypatch.setenv("AI_API_KEY", "test-key")
    monkeypatch.setenv("AI_INPUT_USD_PER_MILLION", "1")
    monkeypatch.setenv("AI_OUTPUT_USD_PER_MILLION", "1")
    monkeypatch.setenv("AI_USD_PLN_RATE", "1")
    monkeypatch.setattr(module.httpx, "Client", FakeHttpClient)
    ledger = RecordingLedger()
    config = ModelConfig(model="test-model", max_output_tokens=10)
    client = RemoteModelClient(config=config, ledger=ledger)
    messages = [{"role": "user", "content": "hello"}]
    tools = [{"type": "function", "function": {"name": "workspace_write",
              "description": "Write file", "parameters": {"type": "object"}}}]

    result = client.generate_with_tools(messages, tools)

    serialized = json.dumps({"messages": messages, "tools": tools},
                            ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    expected_bytes = len(serialized.encode("utf-8")) + 256
    assert ledger.reserved == (Decimal(expected_bytes) + Decimal(10)) / Decimal(1_000_000)
    assert result["content"] == "ok"
    assert ledger.settled[0] == "reservation"
    assert ledger.settled[1] == Decimal(3) / Decimal(1_000_000)


def test_model_client_rejects_malformed_or_oversized_requests_before_reserving(monkeypatch, tmp_path):
    import pytest
    from models.budget import BudgetLedger
    from models.client import RemoteModelClient
    from config.model_config import ModelConfig

    monkeypatch.setenv("AI_ENABLED", "true")
    monkeypatch.setenv("AI_API_KEY", "test-key")
    monkeypatch.setenv("AI_INPUT_USD_PER_MILLION", "1")
    monkeypatch.setenv("AI_OUTPUT_USD_PER_MILLION", "1")
    monkeypatch.setenv("AI_USD_PLN_RATE", "1")
    ledger = BudgetLedger(tmp_path / "budget.db", monthly_limit_pln="2")
    client = RemoteModelClient(ModelConfig(model="test"), ledger)
    with pytest.raises(ValueError):
        client.generate_with_tools([{"role": "user", "content": "x" * 262145}], [])
    with pytest.raises(ValueError):
        client.generate_with_tools([{"role": "user", "content": "hello"}, "not-a-message"], [])
    with pytest.raises(ValueError):
        client.generate_with_tools([{"role": "assistant", "content": None}], [])
    assert ledger.status()["committed_pln"] == "0"


def test_model_client_accepts_tool_call_assistant_messages(monkeypatch, tmp_path):
    from models.budget import BudgetLedger
    from models.client import RemoteModelClient
    from config.model_config import ModelConfig

    monkeypatch.setenv("AI_ENABLED", "true")
    monkeypatch.setenv("AI_API_KEY", "test-key")
    monkeypatch.setenv("AI_INPUT_USD_PER_MILLION", "1")
    monkeypatch.setenv("AI_OUTPUT_USD_PER_MILLION", "1")
    monkeypatch.setenv("AI_USD_PLN_RATE", "1")
    client = RemoteModelClient(ModelConfig(model="test"), BudgetLedger(tmp_path / "budget.db"))
    client._validate_messages([
        {"role": "assistant", "content": "", "tool_calls": [{"id": "call-1"}]},
        {"role": "tool", "tool_call_id": "call-1", "content": "done"},
    ])


def test_model_client_rejects_unhashable_roles_and_invalid_tool_call_shapes():
    import pytest
    from models.client import RemoteModelClient

    for message in (
        {"role": [], "content": "bad"},
        {"role": "user", "content": "bad", "tool_calls": []},
        {"role": "assistant", "content": None, "tool_calls": "not-a-list"},
        {"role": "assistant", "content": None, "tool_calls": [{}] * 33},
    ):
        with pytest.raises(ValueError):
            RemoteModelClient._validate_messages([message])
