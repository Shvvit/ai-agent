from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ModelConfig:
    """Konfiguracja zdalnego modelu; nie uruchamia inference lokalnie."""

    provider: str = "openrouter"
    model: str = ""
    base_url: str = "https://openrouter.ai/api/v1"
    temperature: float = 0.2
    max_output_tokens: int = 2048

    @classmethod
    def from_env(cls) -> ModelConfig:
        provider = os.getenv("AI_PROVIDER", "openrouter").strip().lower()
        model = os.getenv("AI_MODEL", "").strip()
        base_url = os.getenv(
            "AI_BASE_URL", "https://openrouter.ai/api/v1"
        ).strip().rstrip("/")
        raw_temperature = os.getenv("AI_TEMPERATURE", "0.2")
        raw_max_tokens = os.getenv("AI_MAX_OUTPUT_TOKENS", "2048")

        if provider not in {"openrouter", "openai_compatible"}:
            raise ValueError(
                f"Nieobsługiwany provider: {provider}. "
                "Dostępne tryby konfiguracji: openrouter, openai_compatible."
            )
        if not base_url.startswith("https://"):
            raise ValueError("AI_BASE_URL musi używać HTTPS.")
        try:
            temperature = float(raw_temperature)
        except ValueError as exc:
            raise ValueError("AI_TEMPERATURE musi być liczbą.") from exc
        if not 0.0 <= temperature <= 2.0:
            raise ValueError("AI_TEMPERATURE musi mieścić się w zakresie 0–2.")
        try:
            max_output_tokens = int(raw_max_tokens)
        except ValueError as exc:
            raise ValueError("AI_MAX_OUTPUT_TOKENS musi być liczbą całkowitą.") from exc
        if not 1 <= max_output_tokens <= 32768:
            raise ValueError("AI_MAX_OUTPUT_TOKENS musi mieścić się w zakresie 1–32768.")

        return cls(
            provider=provider,
            model=model,
            base_url=base_url,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )
