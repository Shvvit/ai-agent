from __future__ import annotations

import json
import os
import time
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from config.model_config import ModelConfig
from models.budget import BudgetLedger
from security.secrets import EnvironmentSecretProvider


class ModelDisabledError(RuntimeError):
    pass


_MAX_REQUEST_BYTES = 1_048_576
_MAX_RESPONSE_BYTES = 2_097_152
_MAX_MESSAGES = 100
_MAX_TOOLS = 32
_MAX_MESSAGE_CHARS = 262_144
_MAX_REQUEST_WALL_SECONDS = 90.0
_HTTP_IO_TIMEOUT_SECONDS = 5.0


class RemoteModelClient:
    """OpenAI-compatible HTTPS client; disabled unless explicitly enabled and fully priced."""

    def __init__(self, config: ModelConfig | None = None, ledger: BudgetLedger | None = None) -> None:
        self.config = config or ModelConfig.from_env()
        self.ledger = ledger or BudgetLedger(monthly_limit_pln=os.getenv("AI_MONTHLY_BUDGET_PLN", "30"))
        self.enabled = os.getenv("AI_ENABLED", "false").strip().lower() in {"1", "true", "yes"}
        self.api_key = EnvironmentSecretProvider().get_first(("AI_API_KEY", "OPENROUTER_API_KEY")) or ""
        try:
            self.input_price = Decimal(os.getenv("AI_INPUT_USD_PER_MILLION", "0"))
            self.output_price = Decimal(os.getenv("AI_OUTPUT_USD_PER_MILLION", "0"))
            self.usd_pln = Decimal(os.getenv("AI_USD_PLN_RATE", "0"))
        except InvalidOperation as exc:
            raise ValueError("Ceny tokenów i kurs walutowy muszą być liczbami dziesiętnymi.") from exc
        if any(not x.is_finite() or x < 0 for x in (self.input_price, self.output_price)):
            raise ValueError("Ceny tokenów muszą być nieujemne.")
        if self.enabled and (not self.usd_pln.is_finite() or self.usd_pln <= 0):
            raise ValueError("AI_USD_PLN_RATE musi być dodatni przy aktywnym API.")
        if len(self.api_key) > 4096 or any(ord(char) < 33 for char in self.api_key):
            raise ValueError("Klucz API ma nieprawidłowy format.")

    @staticmethod
    def _validate_messages(messages: list[dict[str, Any]]) -> None:
        if not isinstance(messages, list) or not 1 <= len(messages) <= _MAX_MESSAGES:
            raise ValueError("Liczba wiadomości modelu musi wynosić 1–100.")
        allowed_roles = {"system", "user", "assistant", "tool"}
        for message in messages:
            if (
                not isinstance(message, dict)
                or not isinstance(message.get("role"), str)
                or message["role"] not in allowed_roles
            ):
                raise ValueError("Wiadomość modelu ma nieprawidłową strukturę lub rolę.")
            role = message["role"]
            tool_calls = message.get("tool_calls")
            if tool_calls is not None and (
                role != "assistant" or not isinstance(tool_calls, list)
                or len(tool_calls) > 32 or any(not isinstance(call, dict) for call in tool_calls)
            ):
                raise ValueError("Wywołania narzędzi muszą być listą maksymalnie 32 obiektów assistant.")
            content = message.get("content", "")
            if content is not None and not isinstance(content, str):
                raise ValueError("Treść wiadomości musi być tekstem.")
            if isinstance(content, str) and len(content) > _MAX_MESSAGE_CHARS:
                raise ValueError("Treść wiadomości przekracza limit 256 KB.")
            if role in {"system", "user", "tool"} and not isinstance(content, str):
                raise ValueError("Wiadomość system/user/tool musi zawierać tekst.")
            if role == "assistant" and content is None and not isinstance(message.get("tool_calls"), list):
                raise ValueError("Pusta wiadomość assistant wymaga listy tool_calls.")
            if role == "tool" and (
                not isinstance(message.get("tool_call_id"), str)
                or not message["tool_call_id"]
                or len(message["tool_call_id"]) > 200
            ):
                raise ValueError("Wiadomość tool wymaga poprawnego tool_call_id.")

    def _request(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None) -> dict[str, Any]:
        if not self.enabled:
            raise ModelDisabledError("Zdalny model jest wyłączony (AI_ENABLED=false).")
        if not self.api_key or not self.config.model:
            raise ModelDisabledError("Brakuje klucza API lub identyfikatora modelu.")
        if self.input_price <= 0 or self.output_price <= 0 or self.usd_pln <= 0:
            raise ModelDisabledError("Wymagane są jawne ceny tokenów i kurs AI_USD_PLN_RATE.")
        self._validate_messages(messages)
        if tools is not None and (
            not isinstance(tools, list) or len(tools) > _MAX_TOOLS
            or any(not isinstance(tool, dict) for tool in tools)
        ):
            raise ValueError("Schematy narzędzi muszą być listą maksymalnie 32 obiektów.")
        request_material = json.dumps(
            {"messages": messages, "tools": tools or []},
            ensure_ascii=False, separators=(",", ":"), allow_nan=False,
        )
        input_bytes = len(request_material.encode("utf-8")) + 256
        if input_bytes > _MAX_REQUEST_BYTES:
            raise ValueError("Żądanie modelu przekracza limit 1 MiB.")
        reserve = (
            Decimal(input_bytes) * self.input_price
            + Decimal(self.config.max_output_tokens) * self.output_price
        ) / Decimal(1_000_000) * self.usd_pln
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
            # httpx timeouts are inactivity limits, not total request deadlines.
            # The monotonic deadline caps response-body streaming even when the
            # provider continuously trickles chunks; header reads retain the short
            # per-I/O timeout below.
            response_deadline = time.monotonic() + _MAX_REQUEST_WALL_SECONDS
            with httpx.Client(
                timeout=httpx.Timeout(_HTTP_IO_TIMEOUT_SECONDS, connect=10.0),
                follow_redirects=False,
            ) as client:
                with client.stream(
                    "POST", self.config.base_url + "/chat/completions",
                    headers=headers, json=payload,
                ) as response:
                    response.raise_for_status()
                    declared_length = response.headers.get("content-length")
                    if declared_length is not None:
                        # Content-Length is an ASCII decimal byte count. Reject signs,
                        # whitespace, Unicode digits and negative values instead of
                        # relying on int(), which accepts several non-wire formats.
                        if (
                            not declared_length.isascii()
                            or not declared_length.isdigit()
                            or len(declared_length) > 20
                        ):
                            raise RuntimeError("Provider zwrócił nieprawidłowy Content-Length.")
                        if int(declared_length) > _MAX_RESPONSE_BYTES:
                            raise RuntimeError("Odpowiedź modelu przekracza limit 2 MiB.")
                    response_chunks = []
                    response_size = 0
                    for chunk in response.iter_bytes():
                        if time.monotonic() >= response_deadline:
                            raise TimeoutError("Przekroczono limit czasu strumieniowania odpowiedzi modelu (90 s).")
                        response_size += len(chunk)
                        if response_size > _MAX_RESPONSE_BYTES:
                            raise RuntimeError("Odpowiedź modelu przekracza limit 2 MiB.")
                        response_chunks.append(chunk)
                    data = json.loads(b"".join(response_chunks))
            choices = data.get("choices")
            if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
                raise RuntimeError("Provider zwrócił nieprawidłową odpowiedź.")
            message = choices[0].get("message")
            if not isinstance(message, dict):
                raise RuntimeError("Provider zwrócił nieprawidłową wiadomość.")
            usage = data.get("usage")
            if usage is None:
                prompt, completion = input_bytes, self.config.max_output_tokens
            else:
                if not isinstance(usage, dict):
                    raise RuntimeError("Provider zwrócił nieprawidłowe dane usage.")
                prompt = usage.get("prompt_tokens", input_bytes)
                completion = usage.get("completion_tokens", self.config.max_output_tokens)
                if (
                    isinstance(prompt, bool) or not isinstance(prompt, int)
                    or isinstance(completion, bool) or not isinstance(completion, int)
                ):
                    raise RuntimeError("Provider zwrócił nieprawidłowe dane usage.")
            if prompt < 0 or completion < 0 or completion > self.config.max_output_tokens:
                raise RuntimeError("Provider zwrócił nieprawidłowe dane usage.")
            actual = (
                Decimal(prompt) * self.input_price + Decimal(completion) * self.output_price
            ) / Decimal(1_000_000) * self.usd_pln
        except Exception:
            # Unknown provider outcome is conservatively charged at the full reservation.
            # If local persistence is temporarily unavailable, leave the reservation open.
            try:
                self.ledger.settle(reservation)
            except Exception:
                pass
            raise
        self.ledger.settle(reservation, actual)
        return message

    def generate(self, messages: list[dict[str, str]]) -> str:
        message = self._request(messages, None)
        content = message.get("content")
        if not isinstance(content, str):
            raise RuntimeError("Provider nie zwrócił tekstowej odpowiedzi.")
        return content

    def generate_with_tools(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> dict[str, Any]:
        return self._request(messages, tools)
