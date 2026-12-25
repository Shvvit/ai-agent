from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CapturedOutput:
    text: str
    truncated: bool
    original_bytes: int


def capture_output(data: bytes, *, max_bytes: int = 256 * 1024, encoding: str = "utf-8") -> CapturedOutput:
    if not isinstance(data, bytes):
        raise TypeError("Dane wyjściowe muszą być bajtami.")
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or not 1 <= max_bytes <= 4 * 1024 * 1024:
        raise ValueError("max_bytes musi mieścić się w zakresie 1–4 MiB.")
    truncated = len(data) > max_bytes
    tail = data[-max_bytes:] if truncated else data
    text = tail.decode(encoding, errors="replace")
    if truncated:
        text = f"[... obcięto wcześniejsze {len(data) - max_bytes} bajtów ...]\n" + text
    return CapturedOutput(text, truncated, len(data))
