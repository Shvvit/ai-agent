from __future__ import annotations

import os
from decimal import Decimal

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

    def generate(self, messages: list[dict[str, str]]) -> str:
        if not self.enabled:
            raise ModelDisabledError("Zdalny model jest wyłączony (AI_ENABLED=false).")
        if not self.api_key or not self.config.model:
            raise ModelDisabledError("Brakuje klucza API lub identyfikatora modelu.")
        if self.input_price <= 0 or self.output_price <= 0 or self.usd_pln <= 0:
            raise ModelDisabledError("Wymagane są jawne ceny tokenów i kurs AI_USD_PLN_RATE.")
        if not messages or any(not isinstance(m.get("content"), str) for m in messages):
            raise ValueError("Wiadomości modelu mają nieprawidłowy format.")
        # UTF-8 bytes + per-message overhead is a deliberately conservative prompt estimate.
        input_tokens = sum(len(m["content"].encode("utf-8")) + 16 for m in messages)
        reserve = (Decimal(input_tokens) * self.input_price +
                   Decimal(self.config.max_output_tokens) * self.output_price) / Decimal(1_000_000) * self.usd_pln
        reservation = self.ledger.reserve(reserve)
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        if self.config.provider == "openrouter":
            headers["HTTP-Referer"] = "https://localhost/astra"
            headers["X-Title"] = "Astra AI"
        payload = {"model": self.config.model, "messages": messages,
                   "temperature": self.config.temperature, "max_tokens": self.config.max_output_tokens}
        try:
            with httpx.Client(timeout=httpx.Timeout(45.0, connect=10.0), follow_redirects=False) as client:
                response = client.post(self.config.base_url + "/chat/completions", headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
            choices = data.get("choices")
            if not isinstance(choices, list) or not choices:
                raise RuntimeError("Provider zwrócił pustą odpowiedź.")
            content = choices[0].get("message", {}).get("content")
            if not isinstance(content, str):
                raise RuntimeError("Provider zwrócił odpowiedź bez tekstu.")
            usage = data.get("usage") or {}
            prompt = int(usage.get("prompt_tokens", input_tokens))
            completion = int(usage.get("completion_tokens", self.config.max_output_tokens))
            if prompt < 0 or completion < 0 or completion > self.config.max_output_tokens:
                raise RuntimeError("Provider zwrócił nieprawidłowe dane usage.")
            actual = (Decimal(prompt) * self.input_price + Decimal(completion) * self.output_price) / Decimal(1_000_000) * self.usd_pln
            self.ledger.settle(reservation, actual)
            return content
        except Exception:
            # Unknown provider-side outcome is conservatively charged at the full reservation.
            self.ledger.settle(reservation)
            raise
