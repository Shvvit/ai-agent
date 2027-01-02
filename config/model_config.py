from __future__ import annotations

import ipaddress
import math
import os
import re
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class ModelConfig:
    """Konfiguracja zdalnego modelu; nie uruchamia inference lokalnie."""

    provider: str = "openrouter"
    model: str = ""
    base_url: str = "https://openrouter.ai/api/v1"
    temperature: float = 0.2
    max_output_tokens: int = 2048

    def __post_init__(self) -> None:
        if self.provider not in {"openrouter", "openai_compatible"}:
            raise ValueError("Nieobsługiwany provider.")
        if not isinstance(self.model, str) or len(self.model) > 200 or any(ord(c) < 32 for c in self.model):
            raise ValueError("Identyfikator modelu ma nieprawidłowy format.")
        if not isinstance(self.base_url, str) or len(self.base_url) > 2048 or any(ord(c) < 32 for c in self.base_url):
            raise ValueError("AI_BASE_URL ma nieprawidłowy format.")
        try:
            parsed = urlsplit(self.base_url)
            port = parsed.port
        except ValueError as exc:
            raise ValueError("AI_BASE_URL ma nieprawidłowy format.") from exc
        if (
            parsed.scheme.lower() != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or port not in (None, 443)
            or parsed.query
            or parsed.fragment
            or any(character.isspace() for character in self.base_url)
        ):
            raise ValueError("AI_BASE_URL musi być bezpiecznym adresem HTTPS bez danych logowania, query, fragmentu i niestandardowego portu.")
        raw_host = parsed.hostname.lower()
        if raw_host.endswith("..") or "%" in raw_host:
            raise ValueError("AI_BASE_URL nie może wskazywać nieprawidłowego hosta.")
        host = raw_host[:-1] if raw_host.endswith(".") else raw_host
        try:
            host = host.encode("idna").decode("ascii").lower()
        except UnicodeError as exc:
            raise ValueError("AI_BASE_URL ma nieprawidłową nazwę hosta.") from exc
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None:
            if not address.is_global:
                raise ValueError("AI_BASE_URL nie może wskazywać prywatnego ani lokalnego adresu IP.")
        else:
            labels = host.split(".")
            if (
                len(host) > 253 or len(labels) < 2
                or host in {"localhost", "localhost.localdomain", "local"}
                or host.endswith((".localhost", ".localdomain", ".local", ".internal", ".lan", ".home.arpa"))
                or any(
                    not 1 <= len(label) <= 63
                    or not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                    for label in labels
                )
                or not re.fullmatch(r"[a-z][a-z0-9-]{0,61}[a-z0-9]|[a-z]{2,63}", labels[-1])
            ):
                raise ValueError("AI_BASE_URL musi wskazywać poprawną publiczną nazwę DNS.")
        if isinstance(self.temperature, bool) or not isinstance(self.temperature, (int, float)):
            raise ValueError("AI_TEMPERATURE musi być liczbą.")
        if not math.isfinite(float(self.temperature)) or not 0.0 <= self.temperature <= 2.0:
            raise ValueError("AI_TEMPERATURE musi mieścić się w zakresie 0–2.")
        if isinstance(self.max_output_tokens, bool) or not isinstance(self.max_output_tokens, int):
            raise ValueError("AI_MAX_OUTPUT_TOKENS musi być liczbą całkowitą.")
        if not 1 <= self.max_output_tokens <= 32768:
            raise ValueError("AI_MAX_OUTPUT_TOKENS musi mieścić się w zakresie 1–32768.")

    @classmethod
    def from_env(cls) -> ModelConfig:
        provider = os.getenv("AI_PROVIDER", "openrouter").strip().lower()
        model = os.getenv("AI_MODEL", "").strip()
        base_url = os.getenv("AI_BASE_URL", "https://openrouter.ai/api/v1").strip().rstrip("/")
        raw_temperature = os.getenv("AI_TEMPERATURE", "0.2")
        raw_max_tokens = os.getenv("AI_MAX_OUTPUT_TOKENS", "2048")
        try:
            temperature = float(raw_temperature)
        except ValueError as exc:
            raise ValueError("AI_TEMPERATURE musi być liczbą.") from exc
        try:
            max_output_tokens = int(raw_max_tokens)
        except ValueError as exc:
            raise ValueError("AI_MAX_OUTPUT_TOKENS musi być liczbą całkowitą.") from exc
        return cls(
            provider=provider,
            model=model,
            base_url=base_url,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )
