from __future__ import annotations

import json
import os
from decimal import Decimal
from typing import Any

import httpx

from config.model_config import ModelConfig
from models.budget import BudgetLedger


class ModelDisabledError(RuntimeError):
    pass


class RemoteModelClient:
    """OpenAI-compatible HTTPS client; disabled unless explicitly enabled and fully priced."""

    def __init__(self, config: ModelConfig | None = None, ledger: BudgetLedger | None = None) -> None:
        self.config = config or ModelConfig.from_env()
        self.ledger = ledger or BudgetLedger(monthly_limit_pln=os.getenv("AI_MONTHLY_BUDGET_PLN", "30"))
        self.enabled = os.getenv("AI_ENABLED", "false").strip().lower() in {"1", "true", "yes"}
        self.api_key = (os.getenv("AI_API_KEY") or os.getenv("OPENROUTER_API_KEY") or "").strip()
        self.input_price = Decimal(os.getenv("AI_INPUT_USD_PER_MILLION", "0"))
        self.output_price = Decimal(os.getenv("AI_OUTPUT_USD_PER_MILLION", "0"))
        self.usd_pln = Decimal(os.getenv("AI_USD_PLN_RATE", "0"))
        if any(not x.is_finite() or x < 0 for x in (self.input_price, self.output_price)):
            raise ValueError("Ceny tokenów muszą być nieujemne.")
        if self.enabled and (not self.usd_pln.is_finite() or self.usd_pln <= 0):
            raise ValueError("AI_USD_PLN_RATE musi być dodatni przy aktywnym API.")

    def _request(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None) -> dict[str, Any]:
        if not self.enabled:
            raise ModelDisabledError("Zdalny model jest wyłączony (AI_ENABLED=false).")
        if not self.api_key or not self.config.model:
            raise ModelDisabledError("Brakuje klucza API lub identyfikatora modelu.")
        if self.input_price <= 0 or self.output_price <= 0 or self.usd_pln <= 0:
            raise ModelDisabledError("Wymagane są jawne ceny tokenów i kurs AI_USD_PLN_RATE.")
        if not messages or any(not isinstance(m.get("content", ""), str) for m in messages if m.get("role") != "tool"):
            raise ValueError("Wiadomości modelu mają nieprawidłowy format.")
        # Count the complete serialized request, including tool schemas and message metadata.
        # UTF-8 bytes are a conservative upper bound for ordinary tokenizer input units.
        request_material = json.dumps({"messages": messages, "tools": tools or []},
                                      ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        input_bytes = len(request_material.encode("utf-8")) + 256
        # Reserve for the maximum completion and conservative prompt-size estimate.
        reserve = (Decimal(input_bytes) * self.input_price +
                   Decimal(self.config.max_output_tokens) * self.output_price) / Decimal(1_000_000) * self.usd_pln
        reservation = self.ledger.reserve(reserve)
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        if self.config.provider == "openrouter":
            headers["HTTP-Referer"] = "https://localhost/astra"
            headers["X-Title"] = "Astra AI"
        payload: dict[str, Any] = {
            "model": self.config.model, "messages": messages,
            "temperature": self.config.temperature, "max_tokens": self.config.max_output_tokens,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        try:
            with httpx.Client(timeout=httpx.Timeout(45.0, connect=10.0), follow_redirects=False) as client:
                response = client.post(self.config.base_url + "/chat/completions", headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
            choices = data.get("choices")
            if not isinstance(choices, list) or not choices or not isinstance(choices[0].get("message"), dict):
                raise RuntimeError("Provider zwrócił nieprawidłową odpowiedź.")
            message = choices[0]["message"]
            usage = data.get("usage") or {}
            prompt = int(usage.get("prompt_tokens", input_bytes))
            completion = int(usage.get("completion_tokens", self.config.max_output_tokens))
            if prompt < 0 or completion < 0 or completion > self.config.max_output_tokens:
                raise RuntimeError("Provider zwrócił nieprawidłowe dane usage.")
            actual = (Decimal(prompt) * self.input_price + Decimal(completion) * self.output_price) / Decimal(1_000_000) * self.usd_pln
            self.ledger.settle(reservation, actual)
            return message
        except Exception:
            self.ledger.settle(reservation)
            raise

    def generate(self, messages: list[dict[str, str]]) -> str:
        message = self._request(messages, None)
        content = message.get("content")
        if not isinstance(content, str):
            raise RuntimeError("Provider nie zwrócił tekstowej odpowiedzi.")
        return content

    def generate_with_tools(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> dict[str, Any]:
        return self._request(messages, tools)
