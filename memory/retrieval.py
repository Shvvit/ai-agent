from __future__ import annotations

import re
from storage.workspace_store import MemoryItem


def tokenize(text: str, *, max_tokens: int = 12) -> tuple[str, ...]:
    if not isinstance(text, str):
        raise TypeError("Zapytanie pamięci musi być tekstem.")
    return tuple(dict.fromkeys(re.findall(r"[\w-]{2,}", text.casefold())))[:max_tokens]


def rank_memory_items(query: str, items: list[MemoryItem]) -> list[MemoryItem]:
    """Rank substring candidates deterministically; no embeddings or network."""
    tokens = tokenize(query)
    if not tokens:
        return []
    phrase = query.casefold().strip()
    scored: list[tuple[int, str, MemoryItem]] = []
    for item in items:
        haystack = f"{item.kind} {item.content}".casefold()
        matches = sum(1 for token in tokens if token in haystack)
        if not matches:
            continue
        score = matches * 10 + (25 if phrase and phrase in haystack else 0)
        scored.append((score, item.created_at, item))
    scored.sort(key=lambda row: (row[0], row[1], row[2].id), reverse=True)
    return [row[2] for row in scored]
