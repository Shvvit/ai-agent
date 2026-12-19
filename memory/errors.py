from __future__ import annotations


class MemoryErrorBase(Exception):
    """Base exception for the local memory subsystem."""


class MemoryValidationError(MemoryErrorBase, ValueError):
    """Raised when memory input exceeds a documented boundary."""


class EmbeddingsDisabledError(MemoryErrorBase, RuntimeError):
    """Raised because embedding/model inference is intentionally disabled."""
