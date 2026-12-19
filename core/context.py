from __future__ import annotations

import json
import math
import re
import uuid
from contextlib import contextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Iterator, Mapping


_CONTEXT_KEY = re.compile(r"[a-z][a-z0-9_.-]{0,63}")
_SENSITIVE = ("password", "secret", "token", "credential", "apikey", "authorization")


@dataclass(frozen=True, slots=True)
class ExecutionContext:
    correlation_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    task_id: str | None = None
    actor: str = "local-user"
    metadata: Mapping[str, str | int | float | bool | None] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.correlation_id, str) or not re.fullmatch(r"[a-f0-9]{32}", self.correlation_id):
            raise ValueError("correlation_id musi być 32-znakowym identyfikatorem hex.")
        if self.task_id is not None and (not isinstance(self.task_id, str) or not self.task_id or len(self.task_id) > 128):
            raise ValueError("task_id musi mieć 1–128 znaków.")
        if not isinstance(self.actor, str) or not self.actor.strip() or len(self.actor) > 128 or any(ord(char) < 32 for char in self.actor):
            raise ValueError("actor musi mieć 1–128 znaków.")
        if not isinstance(self.metadata, Mapping) or len(self.metadata) > 32:
            raise ValueError("metadata musi być mapą maksymalnie 32 pól.")
        copied: dict[str, str | int | float | bool | None] = {}
        for key, value in self.metadata.items():
            if not isinstance(key, str) or not _CONTEXT_KEY.fullmatch(key):
                raise ValueError("Nieprawidłowy klucz metadata.")
            normalized = key.replace(".", "").replace("-", "").replace("_", "").lower()
            if any(marker in normalized for marker in _SENSITIVE):
                raise ValueError("Dane sekretne nie mogą trafiać do metadata.")
            if value is not None and not isinstance(value, (str, int, float, bool)):
                raise ValueError("Wartości metadata muszą być prostymi typami.")
            if isinstance(value, float) and not math.isfinite(value):
                raise ValueError("Wartości numeryczne metadata muszą być skończone.")
            if isinstance(value, str) and len(value) > 512:
                raise ValueError("Wartość tekstowa metadata przekracza 512 znaków.")
            copied[key] = value
        encoded = json.dumps(copied, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        if len(encoded) > 8_192:
            raise ValueError("metadata przekracza limit 8 KiB.")
        object.__setattr__(self, "metadata", MappingProxyType(copied))


_CURRENT_CONTEXT: ContextVar[ExecutionContext | None] = ContextVar("astra_execution_context", default=None)


def get_execution_context() -> ExecutionContext | None:
    return _CURRENT_CONTEXT.get()


@contextmanager
def bind_execution_context(context: ExecutionContext) -> Iterator[ExecutionContext]:
    if not isinstance(context, ExecutionContext):
        raise TypeError("context musi być instancją ExecutionContext.")
    token: Token[ExecutionContext | None] = _CURRENT_CONTEXT.set(context)
    try:
        yield context
    finally:
        _CURRENT_CONTEXT.reset(token)


__all__ = ["ExecutionContext", "bind_execution_context", "get_execution_context"]
