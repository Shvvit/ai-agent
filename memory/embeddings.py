from __future__ import annotations

from memory.errors import EmbeddingsDisabledError


class EmbeddingsProvider:
    """Explicit fail-closed placeholder: Astra currently performs no inference."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        del texts
        raise EmbeddingsDisabledError(
            "Embeddingi są wyłączone. Astra nie uruchamia lokalnego inference ani zewnętrznego API modeli."
        )
